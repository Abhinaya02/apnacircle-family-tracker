"""WebSocket: sends a snapshot on connect, then streams every location update."""
import asyncio

import jwt
from fastapi import APIRouter, WebSocket

from app.security import decode_access_token
from app.services.locations import (
    CHANNEL,
    LocationUpdate,
    get_all_locations,
    save_location,
)

router = APIRouter()


async def _forward(ws: WebSocket, pubsub) -> None:
    """Redis -> this phone: relay every message published on the channel."""
    async for msg in pubsub.listen():
        if msg["type"] == "message":
            await ws.send_text(f'{{"type":"location","location":{msg["data"]}}}')


async def _receive(ws: WebSocket, redis, member: dict) -> None:
    """This phone -> Redis: accept location updates sent over the socket."""
    while True:
        raw = await ws.receive_text()
        try:
            update = LocationUpdate.model_validate_json(raw)
        except ValueError:
            await ws.send_json({"type": "error", "detail": "invalid location"})
            continue
        await save_location(redis, member, update)


@router.websocket("/ws/locations")
async def ws_locations(ws: WebSocket, token: str = ""):
    # Browsers can't set headers on WebSockets, so the JWT arrives as ?token=...
    try:
        payload = decode_access_token(token)
        member = {"id": int(payload["sub"]), "name": payload["name"]}
    except (jwt.PyJWTError, KeyError, ValueError):
        await ws.close(code=1008)  # policy violation: reject before accepting
        return

    await ws.accept()
    redis = ws.app.state.redis
    pubsub = redis.pubsub()
    await pubsub.subscribe(CHANNEL)  # subscribe FIRST so no update is missed...
    tasks = []
    try:
        # ...then load the snapshot of where everyone currently is.
        await ws.send_json({"type": "snapshot", "locations": await get_all_locations(redis)})
        tasks = [
            asyncio.create_task(_forward(ws, pubsub)),
            asyncio.create_task(_receive(ws, redis, member)),
        ]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.exception()  # mark as handled (a normal disconnect lands here)
    except Exception:
        pass  # client vanished mid-send; cleanup below is what matters
    finally:
        for t in tasks:
            t.cancel()
        await pubsub.unsubscribe(CHANNEL)
        await pubsub.aclose()