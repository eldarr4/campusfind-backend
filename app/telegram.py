"""Send a message to the team's Telegram channel through the bot API."""
import logging

import httpx

from . import config

logger = logging.getLogger("campusfind.telegram")


def is_configured():
    return bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID)


def send(text: str) -> bool:
    """Return True if Telegram accepted the message. Never raises."""
    if not is_configured():
        logger.warning("Telegram is not configured; alert only logged: %s", text)
        return False
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        resp = httpx.post(url, json={"chat_id": config.TELEGRAM_CHAT_ID, "text": text,
                                     "disable_web_page_preview": True}, timeout=10)
        if resp.status_code == 200 and resp.json().get("ok"):
            return True
        logger.error("Telegram rejected the alert (HTTP %s): %s", resp.status_code, resp.text[:200])
    except Exception as exc:  # network problems must never break the app
        logger.error("Could not reach Telegram: %s", exc)
    return False
