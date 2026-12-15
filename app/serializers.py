"""Turn database rows into the camelCase JSON the API returns.

The secret verification detail is only ever shown to the item's poster (or an admin).
"""
from datetime import timezone


def iso(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:  # SQLite returns naive datetimes; they are stored in UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def user_public(user):
    return {"id": user.id, "name": user.name}


def user_out(user):
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role, "createdAt": iso(user.created_at)}


def item_out(item, viewer, extra=None):
    can_see_private = viewer is not None and (viewer.id == item.owner_id or viewer.role == "admin")
    has_secret = bool(item.secret_detail)
    data = {
        "id": item.id,
        "type": item.type,
        "title": item.title,
        "description": item.description,
        "category": item.category,
        "location": {"id": item.location.id, "name": item.location.name},
        "locationDetail": item.location_detail,
        "date": item.date.isoformat(),
        "status": item.status,
        "hasSecret": has_secret,
        "verificationPrompt": (item.verification_prompt or "Describe a detail only the owner would know.") if has_secret else None,
        "photoUrl": f"/uploads/{item.photo_path}" if item.photo_path else None,
        "owner": user_public(item.owner),
        "isMine": viewer is not None and viewer.id == item.owner_id,
        "createdAt": iso(item.created_at),
        "updatedAt": iso(item.updated_at),
        "resolvedAt": iso(item.resolved_at),
    }
    if can_see_private:
        data["secretDetail"] = item.secret_detail
    if extra:
        data.update(extra)
    return data


def claim_out(claim, viewer):
    item = claim.item
    is_finder = viewer.id == item.owner_id or viewer.role == "admin"
    data = {
        "id": claim.id,
        "status": claim.status,
        "message": claim.message,
        "verificationAnswer": claim.verification_answer if (is_finder or viewer.id == claim.claimant_id) else None,
        "claimant": user_public(claim.claimant),
        "item": {"id": item.id, "title": item.title, "type": item.type, "status": item.status,
                 "category": item.category, "owner": user_public(item.owner),
                 "photoUrl": f"/uploads/{item.photo_path}" if item.photo_path else None},
        "createdAt": iso(claim.created_at),
        "decidedAt": iso(claim.decided_at),
        "contact": None,
    }
    if is_finder:
        data["secretDetail"] = item.secret_detail
        data["verificationPrompt"] = item.verification_prompt
    # Contact details are shared only after the finder approves the claim.
    if claim.status == "approved":
        if viewer.id == claim.claimant_id:
            data["contact"] = {"name": item.owner.name, "email": item.owner.email}
        elif is_finder:
            data["contact"] = {"name": claim.claimant.name, "email": claim.claimant.email}
    return data


def match_out(match, viewer, perspective_item_id):
    other = match.found_item if match.lost_item_id == perspective_item_id else match.lost_item
    return {"id": match.id, "score": match.score, "reason": match.reason, "source": match.source,
            "createdAt": iso(match.created_at), "item": item_out(other, viewer)}
