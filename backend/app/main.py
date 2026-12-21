"""ApnaCircle API - Step 2: health endpoints only."""
from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create shared connections once, reuse them for every request.
    app.state.db = create_async_engine(settings.database_url, pool_pre_ping=True)
    app.state.redis = redis.from_url(settings.redis_url, decode_responses=True)
    yield
    # Shutdown: close them cleanly.
    await app.state.redis.aclose()
    await app.state.db.dispose()


app = FastAPI(title="ApnaCircle API", lifespan=lifespan)


@app.get("/healthz")
async def healthz():
    """Liveness: is the process running? Kubernetes livenessProbe uses this."""
    return {"status": "ok"}


@app.get("/readyz")
async def readyz():
    """Readiness: can we reach MySQL and Redis? Kubernetes readinessProbe uses this."""
    checks = {}
    try:
        async with app.state.db.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["mysql"] = "ok"
    except Exception as exc:
        checks["mysql"] = f"error: {type(exc).__name__}"
    try:
        await app.state.redis.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {type(exc).__name__}"

    ready = all(v == "ok" for v in checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ready" if ready else "not ready", **checks},
    )