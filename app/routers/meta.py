"""Reference data for the frontend's dropdowns, plus the health check."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import ai, db as database, telegram
from ..db import get_db
from ..models import CATEGORIES, TYPES, Location
from ..responses import success

router = APIRouter(prefix="/api/v1", tags=["meta"])


@router.get("/meta")
def meta(db: Session = Depends(get_db)):
    locations = [{"id": l.id, "name": l.name} for l in db.scalars(select(Location).order_by(Location.name))]
    return success(200, "Reference data.", {"types": list(TYPES), "categories": list(CATEGORIES),
                                            "locations": locations, "aiEnabled": ai.enabled()})


@router.get("/health")
def health():
    """Used by the watchdog and by the monitor. 503 when the database is unreachable."""
    db_ok = database.ping()
    body = {"status": "ok" if db_ok else "degraded", "database": "up" if db_ok else "down",
            "databaseEngine": database.dialect(), "ai": "gemini" if ai.enabled() else "fallback",
            "telegram": "configured" if telegram.is_configured() else "not configured"}
    if not db_ok:
        from ..monitoring import monitor
        monitor.fire("database", "ALERT", "Database is unreachable")
    return success(200 if db_ok else 503, "Healthy." if db_ok else "Database is unreachable.", body)
