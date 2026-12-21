"""Client for the OSRM public routing API (free, OpenStreetMap-based)."""
import httpx

from app.config import settings

TURN_TEXT = {
    "left": "Turn left",
    "right": "Turn right",
    "slight left": "Bear left",
    "slight right": "Bear right",
    "sharp left": "Turn sharp left",
    "sharp right": "Turn sharp right",
    "uturn": "Make a U-turn",
    "straight": "Continue straight",
}


class RoutingError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def describe_step(step: dict) -> str:
    """Turn an OSRM maneuver into a human sentence."""
    maneuver = step.get("maneuver", {})
    kind = maneuver.get("type", "")
    street = step.get("name") or ""
    if kind == "arrive":
        return "Arrive at your destination"
    if kind == "depart":
        return f"Start on {street}" if street else "Start"
    if kind in ("roundabout", "rotary"):
        exit_no = maneuver.get("exit")
        text = f"Enter the roundabout and take exit {exit_no}" if exit_no else "Enter the roundabout"
    else:
        text = TURN_TEXT.get(maneuver.get("modifier", ""), "Continue")
    return f"{text} onto {street}" if street else text


async def fetch_route(client: httpx.AsyncClient, origin: tuple, dest: tuple) -> dict:
    """origin and dest are (lat, lng). Returns distance, duration, geometry and steps."""
    # OSRM wants longitude first: /route/v1/driving/{lng},{lat};{lng},{lat}
    coords = f"{origin[1]},{origin[0]};{dest[1]},{dest[0]}"
    url = f"{settings.osrm_base_url}/route/v1/driving/{coords}"
    params = {"overview": "full", "geometries": "geojson", "steps": "true"}
    try:
        response = await client.get(url, params=params, timeout=10.0)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise RoutingError("Routing service unavailable") from exc

    if data.get("code") != "Ok" or not data.get("routes"):
        raise RoutingError("No route found between these points", status_code=422)

    route = data["routes"][0]
    steps = [
        {"instruction": describe_step(s), "distance_m": round(s["distance"])}
        for leg in route["legs"]
        for s in leg["steps"]
    ]
    return {
        "distance_m": round(route["distance"]),
        "duration_s": round(route["duration"]),
        # GeoJSON is [lng, lat]; Leaflet wants [lat, lng], so flip each point here.
        "geometry": [[lat, lng] for lng, lat in route["geometry"]["coordinates"]],
        "steps": steps,
    }