"""Family PIN login, member list and a protected 'who am I' endpoint."""
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.deps import get_current_member
from app.security import create_access_token, verify_pin

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 900  # 15 minutes


class LoginRequest(BaseModel):
    member_id: int
    pin: str = Field(pattern=r"^\d{4}$")


@router.get("/members")
async def list_members(request: Request):
    """Names and colors only, so the login screen can show who's who."""
    async with request.app.state.db.connect() as conn:
        rows = await conn.execute(text("SELECT id, name, color FROM family_members ORDER BY id"))
        return [dict(r) for r in rows.mappings().all()]


@router.post("/login")
async def login(body: LoginRequest, request: Request):
    redis = request.app.state.redis
    # Nginx sets X-Real-IP to the phone's real address.
    ip = request.headers.get("x-real-ip") or request.client.host
    fail_key = f"login_fail:{ip}"

    # Rate limit: block an IP after too many wrong PINs (a 4-digit PIN is guessable).
    fails = await redis.get(fail_key)
    if fails and int(fails) >= MAX_FAILED_ATTEMPTS:
        raise HTTPException(429, "Too many attempts. Try again later.")

    async with request.app.state.db.connect() as conn:
        member = (await conn.execute(
            text("SELECT id, name, color FROM family_members WHERE id = :id"),
            {"id": body.member_id},
        )).mappings().first()
        pin_hash = (await conn.execute(
            text("SELECT pin_hash FROM family_settings WHERE id = 1")
        )).scalar_one_or_none()

    # bcrypt is slow on purpose (CPU-heavy), so run it off the event loop.
    pin_ok = bool(member and pin_hash and await asyncio.to_thread(verify_pin, body.pin, pin_hash))
    if not pin_ok:
        count = await redis.incr(fail_key)
        if count == 1:
            await redis.expire(fail_key, LOCKOUT_SECONDS)
        raise HTTPException(401, "Invalid PIN or member")

    await redis.delete(fail_key)
    return {
        "access_token": create_access_token(member["id"], member["name"]),
        "token_type": "bearer",
        "member": dict(member),
    }


@router.get("/me")
async def me(current: dict = Depends(get_current_member)):
    """Protected: only reachable with a valid token."""
    return current