"""CampusFind API: FastAPI backend for the lost-and-found platform."""
import asyncio
import contextlib
import logging
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import config
from .db import init_db
from .errors import ERRORS, ApiError
from .monitoring import monitor
from .responses import error
from .routers import admin, ai, auth, claims, greeting, items, meta
from .seed import seed_if_empty

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("campusfind")


async def _monitor_loop():
    while True:
        await asyncio.sleep(config.MONITOR_INTERVAL_SECONDS)
        try:
            await asyncio.to_thread(monitor.check)
        except Exception:
            logger.exception("Monitor check failed")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if config.SEED_DEMO_DATA:
        seed_if_empty()
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    task = asyncio.create_task(_monitor_loop()) if config.MONITOR_ENABLED else None
    logger.info("CampusFind API started (database: %s)", config.DATABASE_URL.split("@")[-1])
    yield
    if task:
        task.cancel()


app = FastAPI(
    title="CampusFind API",
    description="REST API for CampusFind, the campus lost-and-found platform. Log in with "
                "POST /api/v1/auth/login, then click Authorize and paste the token.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def measure(request: Request, call_next):
    """Feed every request's status and duration to the monitor."""
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        route = request.scope.get("route")
        monitor.record_request(request.method, getattr(route, "path", request.url.path), 500,
                               time.perf_counter() - start)
        raise
    route = request.scope.get("route")
    path = getattr(route, "path", request.url.path)
    if not path.startswith("/uploads"):
        monitor.record_request(request.method, path, response.status_code, time.perf_counter() - start)
    return response


for module in (greeting, meta, auth, items, claims, ai, admin):
    app.include_router(module.router)

config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    return error(exc.status, exc.code, exc.message, exc.details)


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError):
    details = [{"field": str(e["loc"][-1]) if e.get("loc") else "request", "message": e.get("msg", "Invalid value.")}
               for e in exc.errors()]
    return error(400, "VALIDATION_ERROR", ERRORS["VALIDATION_ERROR"][1], details)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "INTERNAL_ERROR")
    status = exc.status_code if code != "INTERNAL_ERROR" else 500
    message = f"No endpoint exists at {request.url.path}." if code == "NOT_FOUND" else ERRORS[code][1]
    response = error(status, code, message)
    if exc.headers and "Allow" in exc.headers:
        response.headers["Allow"] = exc.headers["Allow"]
    return response


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    # Details go to the server log only, never to the client.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return error(500, "INTERNAL_ERROR", ERRORS["INTERNAL_ERROR"][1])
