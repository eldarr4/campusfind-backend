"""FR-01: register and log in with email and password."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..errors import ApiError
from ..models import User
from ..responses import success
from ..security import create_token, hash_password, verify_password
from ..serializers import user_out
from ..validation import validate_login, validate_register
from .common import check, read_json

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register")
async def register(request: Request, db: Session = Depends(get_db)):
    body = await read_json(request)
    check(validate_register(body))
    email = body["email"].strip().lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise ApiError("CONFLICT", "An account with this email already exists.",
                       [{"field": "email", "message": "This email is already registered."}])
    user = User(email=email, name=body["name"].strip(), password_hash=hash_password(body["password"]))
    db.add(user)
    db.commit()
    return success(201, "Account created.", {"token": create_token(user.id, user.role), "user": user_out(user)})


@router.post("/login")
async def login(request: Request, db: Session = Depends(get_db)):
    body = await read_json(request)
    check(validate_login(body))
    user = db.scalar(select(User).where(func.lower(User.email) == body["email"].strip().lower()))
    if user is None or not verify_password(body["password"], user.password_hash):
        raise ApiError("INVALID_CREDENTIALS")
    return success(200, "Logged in.", {"token": create_token(user.id, user.role), "user": user_out(user)})


@router.get("/me")
def me(user: User = Depends(current_user)):
    return success(200, "Current user.", user_out(user))
