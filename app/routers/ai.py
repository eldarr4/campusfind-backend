"""FR-04: AI listing cleanup. The user reviews the suggestion before posting."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import ai
from ..auth import current_user
from ..db import get_db
from ..models import Location, User
from ..responses import success
from ..validation import validate_cleanup_body
from .common import check, read_json

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


@router.post("/cleanup")
async def cleanup(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    body = await read_json(request)
    check(validate_cleanup_body(body))
    names = ai.location_names(db)
    suggestion = ai.cleanup(body["text"].strip(), names, body.get("type"))
    location = None
    if suggestion.get("locationName"):
        loc = db.scalar(select(Location).where(Location.name == suggestion["locationName"]))
        location = {"id": loc.id, "name": loc.name} if loc else None
    suggestion["location"] = location
    suggestion.pop("locationName", None)
    note = "Suggested by Gemini." if suggestion["source"] == "gemini" else "Suggested by the offline helper (Gemini is not configured or unavailable)."
    return success(200, f"Suggestion ready. {note} Review it before posting.", suggestion)
