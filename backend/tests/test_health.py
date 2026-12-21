from fastapi.testclient import TestClient

from app.main import app


def test_healthz():
    # No "with" block, so startup (database/Redis) is skipped.
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}