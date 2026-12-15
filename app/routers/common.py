"""Helpers shared by the routers."""
import json

from fastapi import Request

from ..errors import ApiError

MAX_BODY_BYTES = 10_000


async def read_json(request: Request):
    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise ApiError("PAYLOAD_TOO_LARGE")
    if not raw.strip():
        raise ApiError("VALIDATION_ERROR", details=[{"field": "body", "message": "A JSON object body is required."}])
    try:
        return json.loads(raw)
    except ValueError:
        raise ApiError("INVALID_JSON")


def check(errors):
    if errors:
        raise ApiError("VALIDATION_ERROR", details=errors)
