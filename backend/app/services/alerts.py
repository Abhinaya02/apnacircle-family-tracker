"""Evaluate geofence, destination arrival, and low-battery alerts on each location update."""
import json
import logging

from sqlalchemy import text

from app.services.geofence import Place, detect_events, haversine_m
from app.services.notifications import send_family_alert

logger = logging.getLogger(__name__)

ARRIVAL_RADIUS_M = 100.0
LOW_BATTERY_PCT = 15
MOVING_SPEED_MPS = 1.0  # ~3.6 km/h
LOW_BATTERY_COOLDOWN_S = 1800  # 30 minutes


async def _load_places(engine) -> list[Place]:
    async with engine.connect() as conn:
        rows = (
            await conn.execute(
                text("SELECT id, name, latitude, longitude, radius_m FROM geofence_zones")
            )
        ).fetchall()
    return [Place(id=r[0], name=r[1], lat=r[2], lon=r[3], radius_m=float(r[4])) for r in rows]


async def evaluate_alerts(engine, redis, member: dict, data: dict) -> list[str]:
    """Check all alert rules for one new location payload. Returns list of triggered messages."""
    member_id = member["id"]
    name = member["name"]
    lat, lng = data["lat"], data["lng"]
    triggered: list[str] = []

    # 1. Saved geofence zones (enter / exit)
    places = await _load_places(engine)
    if places:
        state_key = f"geo:inside:{member_id}"
        raw_inside = await redis.smembers(state_key)
        inside_ids = {int(x) for x in raw_inside}
        new_inside, events = detect_events(inside_ids, lat, lng, places)

        pipe = redis.pipeline()
        pipe.delete(state_key)
        if new_inside:
            pipe.sadd(state_key, *[str(pid) for pid in new_inside])
        await pipe.execute()

        for ev in events:
            verb = "arrived at" if ev.kind == "arrived" else "left"
            msg = f"{name} {verb} {ev.place_name}"
            triggered.append(msg)
            await send_family_alert(engine, member_id, "ApnaCircle Geofence", msg)

    # 2. Active trip arrival (<= 100m from pinned destination)
    raw_trip = await redis.get(f"trip:{member_id}")
    if raw_trip:
        try:
            trip = json.loads(raw_trip)
            dest = trip.get("destination") or {}
            d_lat = dest.get("lat") if "lat" in dest else trip.get("dest_lat")
            d_lng = dest.get("lng") if "lng" in dest else trip.get("dest_lng")
            if d_lat is not None and d_lng is not None:
                dist = haversine_m(lat, lng, float(d_lat), float(d_lng))
                arrived_key = f"trip:arrived:{member_id}"
                if dist <= ARRIVAL_RADIUS_M and not await redis.exists(arrived_key):
                    await redis.set(arrived_key, "1", ex=3600)
                    msg = f"{name} has arrived at their destination"
                    triggered.append(msg)
                    await send_family_alert(engine, member_id, "ApnaCircle Arrival", msg)
        except Exception as exc:
            logger.warning("Could not evaluate trip arrival for member %s: %s", member_id, exc)

    # 3. Low battery (< 15%) while moving
    battery = data.get("battery")
    speed = data.get("speed")
    if battery is not None and battery < LOW_BATTERY_PCT and speed is not None and speed > MOVING_SPEED_MPS:
        cooldown_key = f"alert:lowbat:{member_id}"
        if not await redis.exists(cooldown_key):
            await redis.set(cooldown_key, "1", ex=LOW_BATTERY_COOLDOWN_S)
            msg = f"{name}'s battery is at {battery}% while moving"
            triggered.append(msg)
            await send_family_alert(engine, member_id, "ApnaCircle Low Battery", msg)

    return triggered