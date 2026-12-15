"""Admin-only monitoring endpoints used by the dashboard and for live demos."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import ai, telegram
from ..auth import admin_user
from ..db import get_db
from ..models import Alert, Claim, Item, Match, User
from ..monitoring import monitor
from ..responses import success
from ..serializers import iso

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/metrics")
def metrics(admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    counts = {
        "users": db.scalar(select(func.count()).select_from(User)),
        "activeItems": db.scalar(select(func.count()).select_from(Item).where(Item.status == "active")),
        "resolvedItems": db.scalar(select(func.count()).select_from(Item).where(Item.status == "resolved")),
        "pendingClaims": db.scalar(select(func.count()).select_from(Claim).where(Claim.status == "pending")),
        "matches": db.scalar(select(func.count()).select_from(Match)),
    }
    alerts = db.scalars(select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc()).limit(20)).all()
    data = {
        **monitor.snapshot(), "counts": counts,
        "ai": "gemini" if ai.enabled() else "fallback", "telegram": telegram.is_configured(),
        "alerts": [{"id": a.id, "rule": a.rule, "level": a.level, "message": a.message,
                    "delivered": a.delivered, "createdAt": iso(a.created_at)} for a in alerts],
    }
    return success(200, "Metrics.", data)


@router.post("/monitor/run")
def run_checks(admin: User = Depends(admin_user)):
    """Run the alert rules now instead of waiting for the next minute."""
    fired = monitor.check()
    where = "sent to Telegram" if telegram.is_configured() else "logged (Telegram is not configured)"
    message = f"Checks finished. {len(fired)} alert(s) {where}." if fired else "Checks finished. No rule is firing."
    return success(200, message, {"fired": fired})


@router.post("/alerts/test")
def test_alert(admin: User = Depends(admin_user)):
    monitor.fire("test", "INFO", f"Test alert from CampusFind, sent by {admin.name}", force=True)
    return success(200, "Test alert sent." if telegram.is_configured()
                   else "Test alert saved. Telegram is not configured, so it was only logged.", None)


@router.post("/simulate-error")
def simulate_error(request: Request, admin: User = Depends(admin_user)):
    """Raises on purpose so the demo can show the server_errors rule firing."""
    raise RuntimeError("Simulated failure for the monitoring demo")
