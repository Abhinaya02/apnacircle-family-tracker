import asyncio

import pytest
from pydantic import ValidationError

from app.services.locations import LocationUpdate, save_location


class FakeRedis:
    """Stands in for Redis so the test needs no running server."""

    def __init__(self):
        self.store, self.published = {}, []

    async def set(self, key, value, ex=None):
        self.store[key] = value

    async def publish(self, channel, payload):
        self.published.append((channel, payload))


def test_valid_location_accepted():
    LocationUpdate(lat=21.1458, lng=79.0882, battery=80)


@pytest.mark.parametrize("lat,lng,battery", [(91, 0, 50), (0, 181, 50), (0, 0, 101), (0, 0, -1)])
def test_out_of_range_values_rejected(lat, lng, battery):
    with pytest.raises(ValidationError):
        LocationUpdate(lat=lat, lng=lng, battery=battery)


def test_save_location_stores_and_publishes():
    redis = FakeRedis()
    update = LocationUpdate(lat=21.1, lng=79.0, battery=50)
    data = asyncio.run(save_location(redis, {"id": 1, "name": "Amma"}, update))
    assert "loc:1" in redis.store
    assert redis.published[0][0] == "locations"
    assert data["member_id"] == 1