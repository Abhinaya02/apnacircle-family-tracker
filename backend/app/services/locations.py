"""Live location storage (Redis) and broadcast (Redis pub/sub). No history is kept."""
import json
import time

from pydantic import BaseModel, Field

CHANNEL = "locations"
LOCATION_TTL_SECONDS = 86400  # a stale position disappears after 24h


class LocationUpdate(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    battery: int | None = Field(default=None, ge=0, le=100)
    speed: float | None = Field(default=None, ge=0)  # metres per second
    accuracy: float | None = Field(default=None, ge=0)  # metres


async def save_location(redis, member: dict, update: LocationUpdate) -> dict:
    """Overwrite this member's current position and announce it to everyone."""
    data = {
        "member_id": member["id"],
        "name": member["name"],
        **update.model_dump(),
        "ts": int(time.time()),
    }
    payload = json.dumps(data)
    await redis.set(f"loc:{member['id']}", payload, ex=LOCATION_TTL_SECONDS)
    await redis.publish(CHANNEL, payload)
    return data


async def get_all_locations(redis) -> list[dict]:
    """Current position of every member that has one."""
    keys = [key async for key in redis.scan_iter(match="loc:*")]
    values = await redis.mget(keys) if keys else []
    return [json.loads(v) for v in values if v]