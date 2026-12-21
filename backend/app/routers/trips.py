"""Start, list and cancel navigation trips."""
import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.deps import get_current_member
from app.services.osrm import RoutingError, fetch_route
from app.services.trips import TripRequest, build_trip, delete_trip, get_all_trips, save_trip

router = APIRouter(tags=["trips"])


@router.post("/trips", status_code=201)
async def start_trip(body: TripRequest, request: Request, current: dict = Depends(get_current_member)):
    redis = request.app.state.redis
    raw = await redis.get(f"loc:{current['id']}")
    if not raw:
        raise HTTPException(409, "Send your location first")
    origin = json.loads(raw)
    try:
        route = await fetch_route(
            request.app.state.http, (origin["lat"], origin["lng"]), (body.dest_lat, body.dest_lng)
        )
    except RoutingError as exc:
        raise HTTPException(exc.status_code, str(exc))
    trip = build_trip(current, body, route)
    await save_trip(redis, trip)   # replaces any earlier trip by this member
    return trip


@router.get("/trips")
async def list_trips(request: Request, current: dict = Depends(get_current_member)):
    return await get_all_trips(request.app.state.redis)


@router.delete("/trips", status_code=204)
async def cancel_trip(request: Request, current: dict = Depends(get_current_member)):
    await delete_trip(request.app.state.redis, current["id"])
    return Response(status_code=204)