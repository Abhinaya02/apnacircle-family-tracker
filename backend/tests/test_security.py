import jwt
import pytest

from app.config import settings
from app.security import create_access_token, decode_access_token, hash_pin, verify_pin


def test_pin_hash_roundtrip():
    h = hash_pin("1234")
    assert h != "1234"
    assert verify_pin("1234", h)
    assert not verify_pin("9999", h)


def test_token_roundtrip():
    payload = decode_access_token(create_access_token(2, "Aditya"))
    assert payload["sub"] == "2"
    assert payload["name"] == "Aditya"


def test_token_signed_with_wrong_key_is_rejected():
    forged = jwt.encode({"sub": "1", "name": "x"}, "x" * 40, algorithm="HS256")
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(forged)


def test_expired_token_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "jwt_expire_minutes", -1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(create_access_token(1, "x"))