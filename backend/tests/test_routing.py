import asyncio

import httpx
import pytest

from app.services.osrm import RoutingError, describe_step, fetch_route
from app.services.trips import TripRequest, build_trip, google_maps_url

SAMPLE = {
    "code": "Ok",
    "routes": [{
        "distance": 1500.4,
        "duration": 300.2,
        "geometry": {"type": "LineString", "coordinates": [[79.0882, 21.1458], [79.09, 21.15]]},
        "legs": [{"steps": [
            {"distance": 800, "duration": 150, "name": "Wardha Road",
             "maneuver": {"type": "depart", "location": [79.0882, 21.1458]}},
            {"distance": 700, "duration": 150, "name": "Ring Road",
             "maneuver": {"type": "turn", "modifier": "left", "location": [79.09, 21.15]}},
            {"distance": 0, "duration": 0, "name": "",
             "maneuver": {"type": "arrive", "location": [79.09, 21.15]}},
        ]}],
    }],
}


async def _run(handler):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        return await fetch_route(client, (21.1458, 79.0882), (21.15, 79.09))


def test_fetch_route_parses_osrm_response():
    route = asyncio.run(_run(lambda request: httpx.Response(200, json=SAMPLE)))
    assert route["distance_m"] == 1500
    assert route["duration_s"] == 300
    assert route["geometry"][0] == [21.1458, 79.0882]   # flipped to [lat, lng]
    assert [s["instruction"] for s in route["steps"]] == [
        "Start on Wardha Road", "Turn left onto Ring Road", "Arrive at your destination",
    ]


def test_fetch_route_no_route_found():
    handler = lambda request: httpx.Response(200, json={"code": "NoRoute", "routes": []})
    with pytest.raises(RoutingError) as err:
        asyncio.run(_run(handler))
    assert err.value.status_code == 422


def test_fetch_route_server_error():
    with pytest.raises(RoutingError) as err:
        asyncio.run(_run(lambda request: httpx.Response(500)))
    assert err.value.status_code == 502


@pytest.mark.parametrize("step,expected", [
    ({"name": "Wardha Road", "maneuver": {"type": "depart"}}, "Start on Wardha Road"),
    ({"name": "Ring Road", "maneuver": {"type": "turn", "modifier": "left"}}, "Turn left onto Ring Road"),
    ({"name": "", "maneuver": {"type": "turn", "modifier": "straight"}}, "Continue straight"),
    ({"name": "", "maneuver": {"type": "arrive"}}, "Arrive at your destination"),
    ({"name": "", "maneuver": {"type": "roundabout", "exit": 2}}, "Enter the roundabout and take exit 2"),
])
def test_describe_step(step, expected):
    assert describe_step(step) == expected


def test_google_maps_url():
    url = google_maps_url(21.0922, 79.0472)
    assert "destination=21.0922,79.0472" in url
    assert "dir_action=navigate" in url


def test_build_trip_sets_eta_from_duration():
    req = TripRequest(dest_lat=21.0922, dest_lng=79.0472, dest_name="Airport")
    route = {"distance_m": 1000, "duration_s": 600, "geometry": [], "steps": []}
    trip = build_trip({"id": 1, "name": "Amma"}, req, route, now=1000)
    assert trip["eta_ts"] == 1600
    assert trip["dest"]["name"] == "Airport"