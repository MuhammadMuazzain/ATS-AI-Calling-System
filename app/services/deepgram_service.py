"""Deepgram Nova-2 Speech-to-Text streaming service."""

import asyncio
import base64
import json
import logging
from typing import AsyncGenerator, Callable, Optional

import httpx

logger = logging.getLogger(__name__)


class DeepgramService:
    """Streaming STT via Deepgram WebSocket (mulaw 8kHz from Twilio)."""

    DEEPGRAM_WS_URL = "wss://api.deepgram.com/v1/listen"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._client: Optional[httpx.AsyncClient] = None

    def _build_url(self, encoding: str = "mulaw", sample_rate: int = 8000) -> str:
        params = [
            f"encoding={encoding}",
            f"sample_rate={sample_rate}",
            "model=nova-2",
            "language=en",
            "punctuate=true",
            "interim_results=true",
            "utterance_end_ms=1000",
            "vad_events=true",
        ]
        return f"{self.DEEPGRAM_WS_URL}?{'&'.join(params)}"

    async def stream_transcribe(
        self,
        audio_chunks: AsyncGenerator[bytes, None],
        on_transcript: Callable[[str, bool], None],
        on_utterance_end: Optional[Callable[[], None]] = None,
    ) -> None:
        """
        Consume mulaw 8kHz audio chunks and invoke on_transcript(text, is_final).
        Optional on_utterance_end when Deepgram signals end of utterance (for VAD).
        """
        import websockets

        url = self._build_url()
        headers = {"Authorization": f"Token {self.api_key}"}

        async def sender(ws):
            try:
                async for chunk in audio_chunks:
                    await ws.send(chunk)
                await ws.send(json.dumps({"type": "CloseStream"}))
            except Exception as e:
                logger.warning("Deepgram sender error: %s", e)

        async def receiver(ws):
            try:
                async for raw in ws:
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8")
                    msg = json.loads(raw)
                    if "channel" in msg and "alternatives" in msg["channel"]:
                        alt = msg["channel"]["alternatives"][0]
                        text = (alt.get("transcript") or "").strip()
                        if not text:
                            continue
                        is_final = msg.get("is_final", False)
                        on_transcript(text, is_final)
                    if msg.get("type") == "UtteranceEnd" and on_utterance_end:
                        on_utterance_end()
            except Exception as e:
                logger.warning("Deepgram receiver error: %s", e)

        try:
            async with websockets.connect(
                url,
                extra_headers=headers,
                ping_interval=5,
                ping_timeout=20,
                close_timeout=5,
            ) as ws:
                await asyncio.gather(
                    sender(ws),
                    receiver(ws),
                )
        except Exception as e:
            logger.exception("Deepgram WebSocket error: %s", e)
            raise
