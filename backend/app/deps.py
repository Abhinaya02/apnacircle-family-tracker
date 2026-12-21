"""Reusable FastAPI dependencies."""
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.security import decode_access_token

bearer = HTTPBearer(auto_error=False)


async def get_current_member(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    """Protect a route: require a valid 'Authorization: Bearer <token>' header."""
    headers = {"WWW-Authenticate": "Bearer"}
    if creds is None:
        raise HTTPException(401, "Not authenticated", headers=headers)
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token", headers=headers)
    return {"id": int(payload["sub"]), "name": payload["name"]}