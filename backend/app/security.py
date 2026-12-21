"""PIN hashing (bcrypt) and JWT creation/verification."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings


def hash_pin(pin: str) -> str:
    return bcrypt.hashpw(pin.encode(), bcrypt.gensalt()).decode()


def verify_pin(pin: str, pin_hash: str) -> bool:
    return bcrypt.checkpw(pin.encode(), pin_hash.encode())


def create_access_token(member_id: int, name: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(member_id),  # "subject": who this token belongs to
        "name": name,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    # Raises jwt.PyJWTError if the signature is wrong or the token expired.
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])