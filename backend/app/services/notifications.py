"""Firebase Cloud Messaging (FCM) helper with safe dry-run fallback."""
import asyncio
import logging
from pathlib import Path

from sqlalchemy import text

logger = logging.getLogger(__name__)

_firebase_ready = False


def init_firebase(credentials_path: str | None) -> bool:
    """Initialize firebase-admin once if a valid credentials file is configured."""
    global _firebase_ready
    if _firebase_ready:
        return True
    if not credentials_path or not Path(credentials_path).is_file():
        logger.warning("FCM disabled: credentials file not found (%s). Running in log-only mode.", credentials_path)
        return False

    import firebase_admin
    from firebase_admin import credentials

    if not firebase_admin._apps:
        cred = credentials.Certificate(credentials_path)
        firebase_admin.initialize_app(cred)
    _firebase_ready = True
    logger.info("FCM initialized successfully from %s", credentials_path)
    return True


async def get_other_member_tokens(engine, exclude_member_id: int) -> list[str]:
    """Fetch saved FCM tokens for every family member except the sender."""
    async with engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT fcm_token FROM family_members "
                    "WHERE id != :id AND fcm_token IS NOT NULL AND fcm_token != ''"
                ),
                {"id": exclude_member_id},
            )
        ).fetchall()
    return [row[0] for row in rows]


def _send_multicast_sync(tokens: list[str], title: str, body: str) -> int:
    from firebase_admin import messaging

    msg = messaging.MulticastMessage(
        notification=messaging.Notification(title=title, body=body),
        tokens=tokens,
    )
    resp = messaging.send_each_for_multicast(msg)
    return resp.success_count


async def send_family_alert(engine, exclude_member_id: int, title: str, body: str) -> int:
    """Send a push notification to all other family members. Returns sent count."""
    tokens = await get_other_member_tokens(engine, exclude_member_id)
    if not tokens:
        logger.info("[ALERT dry-run/no-tokens] %s — %s", title, body)
        return 0
    if not _firebase_ready:
        logger.info("[ALERT log-only] %s — %s (would send to %d device(s))", title, body, len(tokens))
        return 0
    return await asyncio.to_thread(_send_multicast_sync, tokens, title, body)