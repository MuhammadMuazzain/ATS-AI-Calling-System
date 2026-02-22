"""OpenAI TTS service - stream audio for playback (then convert to mulaw for Twilio)."""

import asyncio
import base64
import io
import logging
from typing import AsyncGenerator, Optional

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

# Twilio expects mulaw 8kHz. OpenAI TTS is PCM (e.g. mp3 or raw). We'll request a format we can convert.
# OpenAI TTS supports: mp3, opus, aac, flac, wav, pcm. For simplicity we use mp3 and convert to linear then mulaw.
# Actually: we need 8kHz mulaw. Easiest: get raw PCM or high-quality and resample + mulaw.
# OpenAI TTS response_format: mp3 (default), opus, aac, flac, wav, pcm. For pcm we get 24kHz by default.
# We'll use mp3, then use a simple approach: decode to PCM, resample to 8k, convert to mulaw.
# To avoid heavy deps we can use pydub (ffmpeg) or just request and use subprocess. For minimal deps use pydub.
# Actually let me use OpenAI's format that gives raw - they have response_format "pcm" and we can resample.
# Checking: TTS pcm returns 24k 16-bit. We need 8k mulaw. So: 24k -> 8k resample, then lin2ulaw.
# We don't have pydub in requirements - add it or use audioop + wave for raw. Python stdlib: audioop has lin2ulaw.
# Resample: simple linear interpolation or use numpy. We have numpy. So: load 24k pcm, resample to 8k, lin2ulaw, base64.
# OpenAI TTS: https://platform.openai.com/docs/guides/text-to-speech
# They support response_format "pcm" with 24000 Hz. So we get 24k 16-bit PCM, resample to 8k, then mulaw.
import audioop
import struct


def _resample_24k_to_8k(pcm_16bit_24k: bytes) -> bytes:
    """Decimate 24kHz to 8kHz (take every 3rd sample)."""
    n = len(pcm_16bit_24k) // 2
    samples = struct.unpack(f"<{n}h", pcm_16bit_24k[: n * 2])
    down = list(samples[::3])
    return struct.pack(f"<{len(down)}h", *down)


def _pcm_16_to_mulaw(pcm_16: bytes) -> bytes:
    return audioop.lin2ulaw(pcm_16, 2)


class OpenAITTSService:
    """OpenAI TTS; outputs mulaw 8kHz chunks for Twilio."""

    def __init__(self, api_key: str, voice: str = "alloy"):
        self.client = AsyncOpenAI(api_key=api_key)
        self.voice = voice

    async def synthesize_to_mulaw_stream(
        self,
        text: str,
        stream_sid: str,
        send_media_callback,
        send_mark_callback,
        *,
        chunk_size_ms: int = 20,
    ) -> None:
        """
        Synthesize text to speech and send media + mark messages to Twilio via callbacks.
        send_media_callback(stream_sid, base64_mulaw_payload)
        send_mark_callback(stream_sid, mark_name)
        """
        # Request PCM 24kHz so we can convert to 8k mulaw
        response = await self.client.audio.speech.create(
            model="tts-1",
            voice=self.voice,
            input=text,
            response_format="pcm",
            speed=1.0,
        )
        pcm_24k = response.content
        if not pcm_24k:
            return
        pcm_8k = _resample_24k_to_8k(pcm_24k)
        mulaw_bytes = _pcm_16_to_mulaw(pcm_8k)
        # Send in chunks (~160 bytes per 20ms at 8kHz mulaw)
        bytes_per_chunk = 160 * (chunk_size_ms // 20)
        offset = 0
        mark_id = 0
        while offset < len(mulaw_bytes):
            chunk = mulaw_bytes[offset : offset + bytes_per_chunk]
            offset += len(chunk)
            if chunk:
                b64 = base64.b64encode(chunk).decode("ascii")
                await send_media_callback(stream_sid, b64)
        mark_name = f"tts_{stream_sid}_{mark_id}"
        await send_mark_callback(stream_sid, mark_name)
