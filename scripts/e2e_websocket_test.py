#!/usr/bin/env python3
"""
End-to-end WebSocket test: connects to /api/voice/stream and sends Twilio-like
connected -> start -> media (fake base64 mulaw) -> stop. Use for local verification.
Run server first: uvicorn app.main:app --reload
"""

import asyncio
import base64
import json
import sys

# pip install websockets
import websockets


async def run(ws_url: str):
    print(f"Connecting to {ws_url} ...")
    async with websockets.connect(ws_url) as ws:
        # 1. Simulate Twilio connected
        await ws.send(json.dumps({"event": "connected", "protocol": "Call", "version": "1.0.0"}))
        # 2. Start with streamSid and callSid
        await ws.send(json.dumps({
            "event": "start",
            "sequenceNumber": "1",
            "start": {
                "streamSid": "MZtest123",
                "callSid": "CAtest456",
                "accountSid": "ACtest",
                "tracks": ["inbound"],
                "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": 8000, "channels": 1},
                "customParameters": {"candidateName": "Test User", "candidateId": "e2e-1"},
            },
            "streamSid": "MZtest123",
        }))
        # 3. Send a few fake media chunks (small mulaw payload)
        fake_mulaw = base64.b64encode(b"\xff" * 320).decode("ascii")
        for i in range(5):
            await ws.send(json.dumps({
                "event": "media",
                "sequenceNumber": str(2 + i),
                "media": {"track": "inbound", "chunk": str(1 + i), "timestamp": str(i * 20), "payload": fake_mulaw},
                "streamSid": "MZtest123",
            }))
            await asyncio.sleep(0.05)
        # 4. Stop
        await ws.send(json.dumps({
            "event": "stop",
            "sequenceNumber": "10",
            "stop": {"accountSid": "ACtest", "callSid": "CAtest456"},
            "streamSid": "MZtest123",
        }))
        # 5. Read a few responses (media/mark from server)
        for _ in range(20):
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=2.0)
                data = json.loads(msg)
                print("<-", data.get("event"), data.get("streamSid", "")[:12] if data.get("streamSid") else "")
            except asyncio.TimeoutError:
                break
    print("Done.")


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "ws://localhost:8000/api/voice/stream"
    asyncio.run(run(url))
