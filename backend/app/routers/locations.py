"""REST endpoints for sending and reading live locations."""
from fastapi import APIRouter, Depends, Request

from app.deps import get_current_member
from app.services.locations import LocationUpdate, get_all_locations, save_location

router = APIRouter(tags=["locations"])


@router.post("/locations")
async def post_location(
    update: LocationUpdate,
    request: Request,
    current: dict = Depends(get_current_member),
):
    return await save_location(request.app.state.redis, current, update)


@router.get("/locations")
async def list_locations(request: Request, current: dict = Depends(get_current_member)):
    return await get_all_locations(request.app.state.redis)