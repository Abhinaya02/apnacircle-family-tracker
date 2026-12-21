"""Dev helper: log in, open the live WebSocket and print every message.
Usage: python scripts/ws_listen.py <member_id> <pin>
"""
import asyncio
import sys

import httpx
import websockets

BASE = "localhost:8080"


async def main(member_id: int, pin: str) -> None:
    r = httpx.post(f"http://{BASE}/api/auth/login", json={"member_id": member_id, "pin": pin})
    r.raise_for_status()
    token = r.json()["access_token"]
    async with websockets.connect(f"ws://{BASE}/ws/locations?token={token}") as ws:
        print("connected, waiting for messages...")
        async for message in ws:
            print(message)


asyncio.run(main(int(sys.argv[1]), sys.argv[2]))