"""Claims: FR-06 submit, FR-07 approve/reject, FR-09 verification of a private detail."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..auth import current_user, is_admin
from ..db import get_db
from ..errors import ApiError
from ..models import Claim, Item, User
from ..responses import success
from ..serializers import claim_out
from ..validation import validate_claim_body, validate_claim_decision
from .common import check, read_json
from .items import get_visible

router = APIRouter(prefix="/api/v1", tags=["claims"])

_LOAD = (joinedload(Claim.claimant), joinedload(Claim.item).joinedload(Item.owner))


@router.post("/items/{item_id}/claims")
async def create_claim(item_id: int, request: Request, user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    item = get_visible(db, item_id, user)
    if item.type != "found":
        raise ApiError("CONFLICT", "Claims can only be made on found items.")
    if item.owner_id == user.id:
        raise ApiError("CONFLICT", "You cannot claim an item you posted.")
    if item.status != "active":
        raise ApiError("CONFLICT", "This item has already been returned.")
    body = await read_json(request)
    check(validate_claim_body(body, needs_answer=bool(item.secret_detail)))
    if db.scalar(select(Claim.id).where(Claim.item_id == item.id, Claim.claimant_id == user.id,
                                        Claim.status == "pending")):
        raise ApiError("CONFLICT", "You already have a pending claim on this item.")
    if db.scalar(select(func.count()).select_from(Claim).where(
            Claim.item_id == item.id, Claim.claimant_id == user.id)) >= 3:
        raise ApiError("CONFLICT", "You have reached the limit of 3 claims on this item.")

    answer = body.get("verificationAnswer")
    claim = Claim(item_id=item.id, claimant_id=user.id, message=body["message"].strip(),
                  verification_answer=answer.strip() if isinstance(answer, str) and answer.strip() else None)
    db.add(claim)
    db.commit()
    claim = db.scalar(select(Claim).options(*_LOAD).where(Claim.id == claim.id))
    return success(201, "Claim submitted. The finder will review it.", claim_out(claim, user))


@router.get("/items/{item_id}/claims")
def list_item_claims(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The poster sees every claim on the item; anyone else sees only their own."""
    item = get_visible(db, item_id, user)
    query = select(Claim).options(*_LOAD).where(Claim.item_id == item.id)
    if item.owner_id != user.id and not is_admin(user):
        query = query.where(Claim.claimant_id == user.id)
    claims = db.scalars(query.order_by(Claim.created_at.desc())).all()
    return success(200, "Claims retrieved successfully.", [claim_out(c, user) for c in claims])


@router.get("/claims")
def list_my_claims(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """role=sent (claims I made, default) or role=received (claims on my items)."""
    role = request.query_params.get("role", "sent")
    if role not in ("sent", "received"):
        raise ApiError("VALIDATION_ERROR", details=[{"field": "role", "message": "role must be one of: sent, received."}])
    query = select(Claim).options(*_LOAD)
    if role == "sent":
        query = query.where(Claim.claimant_id == user.id)
    else:
        query = query.join(Item, Item.id == Claim.item_id).where(Item.owner_id == user.id)
    claims = db.scalars(query.order_by(Claim.created_at.desc())).all()
    return success(200, "Claims retrieved successfully.", [claim_out(c, user) for c in claims])


@router.patch("/claims/{claim_id}")
async def decide_claim(claim_id: int, request: Request, user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    """The finder sets status to approved/rejected; the claimant may set withdrawn.

    Approving is one transaction: the claim is approved, every other pending claim
    on the item is rejected and the item is marked resolved.
    """
    claim = db.scalar(select(Claim).options(*_LOAD).where(Claim.id == claim_id))
    is_finder = claim is not None and (claim.item.owner_id == user.id or is_admin(user))
    if claim is None or not (is_finder or claim.claimant_id == user.id):
        raise ApiError("NOT_FOUND", f"Claim {claim_id} was not found.")

    body = await read_json(request)
    check(validate_claim_decision(body))
    new_status = body["status"]
    if claim.status != "pending":
        raise ApiError("CONFLICT", f"This claim is already {claim.status}.")
    if new_status == "withdrawn" and claim.claimant_id != user.id:
        raise ApiError("FORBIDDEN", "Only the student who made the claim can withdraw it.")
    if new_status in ("approved", "rejected") and not is_finder:
        raise ApiError("FORBIDDEN", "Only the finder who posted this item can approve or reject claims.")
    if new_status == "approved" and claim.item.status != "active":
        raise ApiError("CONFLICT", "This item has already been returned.")

    now = datetime.now(timezone.utc)
    claim.status, claim.decided_at = new_status, now
    if new_status == "approved":
        item = claim.item
        item.status, item.resolved_at, item.updated_at = "resolved", now, now
        for other in item.claims:
            if other.id != claim.id and other.status == "pending":
                other.status, other.decided_at = "rejected", now
    db.commit()
    messages = {"approved": "Claim approved. The item is marked as returned and contact details are shared.",
                "rejected": "Claim rejected.", "withdrawn": "Claim withdrawn."}
    return success(200, messages[new_status], claim_out(claim, user))
