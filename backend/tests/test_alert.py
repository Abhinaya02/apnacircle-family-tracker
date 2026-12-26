import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.alerts import evaluate_alerts
from app.services.geofence import Place


class FakeRedis:
    def __init__(self):
        self.sets = {}
        self.kv = {}

    async def smembers(self, key):
        return self.sets.get(key, set())

    def pipeline(self):
        pipe = MagicMock()
        ops = []
        pipe.delete = lambda k: ops.append(("del", k))
        pipe.sadd = lambda k, *vals: ops.append(("sadd", k, vals))

        async def execute():
            for op in ops:
                if op[0] == "del":
                    self.sets.pop(op[1], None)
                elif op[0] == "sadd":
                    self.sets.setdefault(op[1], set()).update(op[2])

        pipe.execute = execute
        return pipe

    async def get(self, key):
        return self.kv.get(key)

    async def set(self, key, val, ex=None):
        self.kv[key] = val

    async def exists(self, key):
        return key in self.kv


@pytest.mark.asyncio
async def test_geofence_and_low_battery_alerts():
    redis = FakeRedis()
    engine = MagicMock()
    member = {"id": 1, "name": "Amma"}
    places = [Place(id=10, name="Home", lat=21.1458, lon=79.0882, radius_m=150.0)]

    with (
        patch("app.services.alerts._load_places", new=AsyncMock(return_value=places)),
        patch("app.services.alerts.send_family_alert", new=AsyncMock(return_value=1)) as mock_send,
    ):
        # Enter Home with 12% battery while moving (2.5 m/s)
        triggered = await evaluate_alerts(
            engine,
            redis,
            member,
            {"lat": 21.1458, "lng": 79.0882, "battery": 12, "speed": 2.5},
        )
        assert "Amma arrived at Home" in triggered
        assert "Amma's battery is at 12% while moving" in triggered
        assert mock_send.await_count == 2

        # Second update at same spot: cooldown stops duplicate low-battery alert
        triggered_2 = await evaluate_alerts(
            engine,
            redis,
            member,
            {"lat": 21.1458, "lng": 79.0882, "battery": 11, "speed": 2.5},
        )
        assert triggered_2 == []
        assert mock_send.await_count == 2


@pytest.mark.asyncio
async def test_trip_arrival_within_100m():
    redis = FakeRedis()
    engine = MagicMock()
    member = {"id": 2, "name": "Adhi"}
    redis.kv["trip:2"] = json.dumps({"destination": {"lat": 21.1500, "lng": 79.0900}})

    with (
        patch("app.services.alerts._load_places", new=AsyncMock(return_value=[])),
        patch("app.services.alerts.send_family_alert", new=AsyncMock(return_value=1)) as mock_send,
    ):
        triggered = await evaluate_alerts(
            engine,
            redis,
            member,
            {"lat": 21.1502, "lng": 79.0901, "battery": 80, "speed": 1.5},
        )
        assert "Adhi has arrived at their destination" in triggered
        assert mock_send.await_count == 1