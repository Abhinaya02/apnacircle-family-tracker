"""Endpoint to save the current member's FCM Web Push device token."""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.deps import get_current_member

router = APIRouter(prefix="/notifications", tags=["notifications"])


class FcmTokenBody(BaseModel):
    token: str = Field(min_length=10, max_length=512)


@router.post("/token")
async def register_fcm_token(
    body: FcmTokenBody,
    request: Request,
    current: dict = Depends(get_current_member),
):
    async with request.app.state.db.begin() as conn:
        await conn.execute(
            text("UPDATE family_members SET fcm_token = :t WHERE id = :id"),
            {"t": body.token, "id": current["id"]},
        )
    return {"status": "ok"}