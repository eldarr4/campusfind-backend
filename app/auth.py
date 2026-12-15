"""Authentication dependencies: Bearer JWT -> User row."""
import re

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .db import get_db
from .errors import ApiError
from .models import User
from .security import decode_token

_BEARER = re.compile(r"^Bearer\s+(\S+)$", re.IGNORECASE)


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """FastAPI dependency: returns the logged-in user or raises 401."""
    match = _BEARER.match(request.headers.get("authorization", "").strip())
    user_id = decode_token(match.group(1)) if match else None
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise ApiError("UNAUTHORIZED")
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise ApiError("FORBIDDEN", "Only administrators can use this endpoint.")
    return user


def is_admin(user: User) -> bool:
    return user.role == "admin"
