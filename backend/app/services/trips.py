"""Active trips: one per member, stored in Redis with an expiry. No trip history."""
import json
import time

from pydantic import BaseModel, Field

TRIP_CHANNEL = "trips"
TRIP_TTL_SECONDS = 6 * 3600


class TripRequest(BaseModel):
    dest_lat: float = Field(ge=-90, le=90)
    dest_lng: float = Field(ge=-180, le=180)
    dest_name: str | None = Field(default=None, max_length=60)


def google_maps_url(lat: float, lng: float) -> str:
    # Opens Google Maps with voice navigation, starting from the phone's own position.
    return f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}&travelmode=driving&dir_action=navigate"


def build_trip(member: dict, req: TripRequest, route: dict, now: int | None = None) -> dict:
    now = int(time.time()) if now is None else now
    return {
        "member_id": member["id"],
        "name": member["name"],
        "dest": {"lat": req.dest_lat, "lng": req.dest_lng, "name": req.dest_name},
        "started_ts": now,
        "eta_ts": now + route["duration_s"],
        "route": route,
        "google_maps_url": google_maps_url(req.dest_lat, req.dest_lng),
    }


async def save_trip(redis, trip: dict) -> None:
    await redis.set(f"trip:{trip['member_id']}", json.dumps(trip), ex=TRIP_TTL_SECONDS)
    await redis.publish(TRIP_CHANNEL, json.dumps({"type": "trip_started", "trip": trip}))


async def get_all_trips(redis) -> list[dict]:
    keys = [key async for key in redis.scan_iter(match="trip:*")]
    values = await redis.mget(keys) if keys else []
    return [json.loads(v) for v in values if v]


async def delete_trip(redis, member_id: int) -> None:
    await redis.delete(f"trip:{member_id}")
    await redis.publish(TRIP_CHANNEL, json.dumps({"type": "trip_ended", "member_id": member_id}))