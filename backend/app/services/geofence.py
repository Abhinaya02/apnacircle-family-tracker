import math
from dataclasses import dataclass

EXIT_FACTOR = 1.2


@dataclass(frozen=True)
class Place:
    id: int
    name: str
    lat: float
    lon: float
    radius_m: float = 100.0


@dataclass(frozen=True)
class GeoEvent:
    kind: str  # "arrived" or "left"
    place_id: int
    place_name: str


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def detect_events(inside_ids, lat, lon, places):
    """Return (new_inside_ids, events) for one new position."""
    new_inside = set()
    events = []
    for place in places:
        dist = haversine_m(lat, lon, place.lat, place.lon)
        was_inside = place.id in inside_ids
        if was_inside:
            if dist <= place.radius_m * EXIT_FACTOR:
                new_inside.add(place.id)
            else:
                events.append(GeoEvent("left", place.id, place.name))
        elif dist <= place.radius_m:
            new_inside.add(place.id)
            events.append(GeoEvent("arrived", place.id, place.name))
    return new_inside, events