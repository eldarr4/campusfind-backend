"""Items (lost and found posts): FR-02 post, FR-03 browse/filter, FR-08 resolve, FR-10 photo, FR-05 matches."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Request, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from .. import ai, config
from ..auth import current_user, is_admin
from ..db import get_db
from ..errors import ApiError
from ..models import Claim, Item, Location, Match, User
from ..responses import success
from ..serializers import item_out, match_out
from ..validation import parse_date, validate_item_body, validate_list_query
from .common import check, read_json

router = APIRouter(prefix="/api/v1/items", tags=["items"])

_LOAD = (joinedload(Item.owner), joinedload(Item.location))


def _now():
    return datetime.now(timezone.utc)


def get_item_or_404(db, item_id):
    item = db.scalar(select(Item).options(*_LOAD).where(Item.id == item_id))
    if item is None:
        raise ApiError("NOT_FOUND", f"Item {item_id} was not found.")
    return item


def get_visible(db, item_id, user):
    """Active items are visible to every logged-in student. Resolved ones only to the poster,
    admins and students who claimed them. Hidden items return 404 so their existence is not confirmed."""
    item = get_item_or_404(db, item_id)
    if item.status == "active" or item.owner_id == user.id or is_admin(user):
        return item
    if db.scalar(select(Claim.id).where(Claim.item_id == item.id, Claim.claimant_id == user.id)):
        return item
    raise ApiError("NOT_FOUND", f"Item {item_id} was not found.")


def get_editable(db, item_id, user):
    item = get_visible(db, item_id, user)
    if item.owner_id != user.id and not is_admin(user):
        raise ApiError("FORBIDDEN", "Only the student who posted this item can change it.")
    return item


def _location_or_error(db, location_id):
    location = db.get(Location, location_id)
    if location is None:
        raise ApiError("VALIDATION_ERROR", details=[{"field": "locationId", "message": "Unknown location."}])
    return location


def _apply(item, body):
    secret = body.get("secretDetail")
    prompt = body.get("verificationPrompt")
    description = body.get("description")
    detail = body.get("locationDetail")
    item.type = body["type"]
    item.title = body["title"].strip()
    item.description = description.strip() if isinstance(description, str) else ""
    item.category = body["category"]
    item.location_id = body["locationId"]
    item.location_detail = detail.strip() or None if isinstance(detail, str) else None
    item.date = parse_date(body["date"])
    item.secret_detail = secret.strip() if isinstance(secret, str) else None
    item.verification_prompt = prompt.strip() if isinstance(prompt, str) and item.secret_detail else None


def _owner_stats(db, ids):
    """Pending claim and match counts for the poster's own list."""
    if not ids:
        return {}, {}
    pending = dict(db.execute(select(Claim.item_id, func.count()).where(
        Claim.item_id.in_(ids), Claim.status == "pending").group_by(Claim.item_id)).all())
    matches = {}
    for column in (Match.lost_item_id, Match.found_item_id):
        for item_id, n in db.execute(select(column, func.count()).where(column.in_(ids)).group_by(column)):
            matches[item_id] = matches.get(item_id, 0) + n
    return pending, matches


@router.get("")
def list_items(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    errors, f = validate_list_query(request.query_params)
    check(errors)

    query = select(Item)
    if f.get("mine"):
        query = query.where(Item.owner_id == user.id)
        if "status" in f:
            query = query.where(Item.status == f["status"])
    elif is_admin(user):
        if "ownerId" in f:
            query = query.where(Item.owner_id == f["ownerId"])
        if "status" in f:
            query = query.where(Item.status == f["status"])
    else:
        # Students browse active posts only; resolved posts leave the listings (FR-08).
        if f.get("status") == "resolved":
            raise ApiError("FORBIDDEN", "Only your own resolved items can be listed. Add mine=true.")
        query = query.where(Item.status == "active")

    for key, column in (("type", Item.type), ("category", Item.category), ("locationId", Item.location_id)):
        if key in f:
            query = query.where(column == f[key])
    if "dateFrom" in f:
        query = query.where(Item.date >= f["dateFrom"])
    if "dateTo" in f:
        query = query.where(Item.date <= f["dateTo"])
    if "search" in f:
        like = f"%{f['search'].lower()}%"
        query = query.where(or_(func.lower(Item.title).like(like), func.lower(Item.description).like(like),
                                func.lower(func.coalesce(Item.location_detail, "")).like(like)))

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.options(*_LOAD).order_by(Item.created_at.desc(), Item.id.desc())
                      .offset((f["page"] - 1) * f["perPage"]).limit(f["perPage"])).all()

    if f.get("mine"):
        pending, matches = _owner_stats(db, [i.id for i in rows])
        data = [item_out(i, user, {"pendingClaims": pending.get(i.id, 0), "matchCount": matches.get(i.id, 0)})
                for i in rows]
    else:
        data = [item_out(i, user) for i in rows]
    return success(200, "Items retrieved successfully.", data,
                   {"total": total, "page": f["page"], "perPage": f["perPage"]})


@router.get("/{item_id}")
def get_item(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = get_visible(db, item_id, user)
    extra = None
    if item.owner_id == user.id or is_admin(user):
        pending, matches = _owner_stats(db, [item.id])
        extra = {"pendingClaims": pending.get(item.id, 0), "matchCount": matches.get(item.id, 0)}
    else:
        mine = db.scalar(select(Claim).where(Claim.item_id == item.id, Claim.claimant_id == user.id)
                         .order_by(Claim.created_at.desc()))
        extra = {"myClaim": {"id": mine.id, "status": mine.status} if mine else None}
    return success(200, "Item retrieved successfully.", item_out(item, user, extra))


@router.post("")
async def create_item(request: Request, background: BackgroundTasks,
                      user: User = Depends(current_user), db: Session = Depends(get_db)):
    body = await read_json(request)
    check(validate_item_body(body))
    _location_or_error(db, body["locationId"])
    if body.get("status", "active") != "active":
        raise ApiError("VALIDATION_ERROR", details=[{"field": "status", "message": "New items are always active."}])

    title = body["title"].strip()
    duplicate = db.scalar(select(Item).where(Item.owner_id == user.id, Item.status == "active",
                                             Item.type == body["type"], func.lower(Item.title) == title.lower()))
    if duplicate:
        raise ApiError("CONFLICT", f"You already have an active {body['type']} item titled '{duplicate.title}' (#{duplicate.id}).")

    item = Item(owner_id=user.id, status="active")
    _apply(item, body)
    db.add(item)
    db.commit()
    background.add_task(ai.refresh_matches_background, item.id)
    item = get_item_or_404(db, item.id)
    return success(201, "Item created successfully. Looking for matches…", item_out(item, user))


@router.put("/{item_id}")
async def update_item(item_id: int, request: Request, background: BackgroundTasks,
                      user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = get_editable(db, item_id, user)
    body = await read_json(request)
    check(validate_item_body(body))
    _location_or_error(db, body["locationId"])

    new_status = body.get("status", item.status)
    if item.status == "resolved" and new_status != "active":
        raise ApiError("CONFLICT", "This item is already resolved. Set status to 'active' to reopen it before editing.")
    if body["type"] != item.type and db.scalar(select(Claim.id).where(Claim.item_id == item.id)):
        raise ApiError("CONFLICT", "The type cannot change after someone has claimed this item.")

    _apply(item, body)
    if new_status != item.status:
        item.resolved_at = _now() if new_status == "resolved" else None
    item.status = new_status
    item.updated_at = _now()
    db.commit()
    background.add_task(ai.refresh_matches_background, item.id)
    return success(200, "Item updated successfully.", item_out(get_item_or_404(db, item.id), user))


@router.post("/{item_id}/resolve")
def resolve_item(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """FR-08: mark as returned. Open claims are closed in the same transaction."""
    item = get_editable(db, item_id, user)
    if item.status == "resolved":
        raise ApiError("CONFLICT", "This item is already resolved.")
    now = _now()
    item.status, item.resolved_at, item.updated_at = "resolved", now, now
    for claim in item.claims:
        if claim.status == "pending":
            claim.status, claim.decided_at = "rejected", now
    db.commit()
    return success(200, "Item marked as resolved.", item_out(item, user))


@router.delete("/{item_id}")
def delete_item(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = get_editable(db, item_id, user)
    photo = item.photo_path
    db.delete(item)
    db.commit()
    if photo:
        (config.UPLOAD_DIR / photo).unlink(missing_ok=True)
    return success(200, "Item deleted successfully.", None)


# ---------------------------------------------------------------- photos (FR-10)
_SIGNATURES = ((b"\xff\xd8\xff", "jpg"), (b"\x89PNG\r\n\x1a\n", "png"), (b"GIF8", "gif"))


def _image_ext(head):
    for sig, ext in _SIGNATURES:
        if head.startswith(sig):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


@router.post("/{item_id}/photo")
async def upload_photo(item_id: int, file: UploadFile, user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    item = get_editable(db, item_id, user)
    content = await file.read(config.MAX_PHOTO_BYTES + 1)
    if len(content) > config.MAX_PHOTO_BYTES:
        raise ApiError("PAYLOAD_TOO_LARGE", f"Photos can be at most {config.MAX_PHOTO_BYTES // (1024 * 1024)} MB.")
    ext = _image_ext(content[:16])
    if ext is None:
        raise ApiError("UNSUPPORTED_MEDIA_TYPE", "Upload a JPEG, PNG, WebP or GIF image.")
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    (config.UPLOAD_DIR / name).write_bytes(content)
    old = item.photo_path
    item.photo_path, item.updated_at = name, _now()
    db.commit()
    if old:
        (config.UPLOAD_DIR / old).unlink(missing_ok=True)
    return success(200, "Photo uploaded.", item_out(item, user))


@router.delete("/{item_id}/photo")
def delete_photo(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = get_editable(db, item_id, user)
    if item.photo_path:
        (config.UPLOAD_DIR / item.photo_path).unlink(missing_ok=True)
        item.photo_path, item.updated_at = None, _now()
        db.commit()
    return success(200, "Photo removed.", item_out(item, user))


# ---------------------------------------------------------------- matches (FR-05)
def _matches_for(db, item, user):
    column, other = ((Match.lost_item_id, Match.found_item_id) if item.type == "lost"
                     else (Match.found_item_id, Match.lost_item_id))
    rows = db.scalars(
        select(Match).join(Item, Item.id == other).where(column == item.id, Item.status == "active")
        .options(joinedload(Match.lost_item).joinedload(Item.owner), joinedload(Match.lost_item).joinedload(Item.location),
                 joinedload(Match.found_item).joinedload(Item.owner), joinedload(Match.found_item).joinedload(Item.location))
        .order_by(Match.score.desc())
    ).unique().all()
    return [match_out(m, user, item.id) for m in rows]


@router.get("/{item_id}/matches")
def list_matches(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = get_editable(db, item_id, user)
    data = _matches_for(db, item, user)
    return success(200, "Matches retrieved successfully.", data,
                   {"total": len(data), "aiEnabled": ai.enabled()})


@router.post("/{item_id}/matches/refresh")
def refresh_matches(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = get_editable(db, item_id, user)
    ai.refresh_matches(db, item)
    data = _matches_for(db, item, user)
    return success(200, "Matches refreshed.", data, {"total": len(data), "aiEnabled": ai.enabled()})
