"""Twilio Media Streams WebSocket handler - receives/sends audio and runs AI pipeline."""

import asyncio
import base64
import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import settings
from app.services.deepgram_service import DeepgramService
from app.services.gemini_service import GeminiService
from app.services.openai_tts_service import OpenAITTSService
from app.services.conversation_manager import ConversationManager, ConversationState
from app.db.session import async_session
from app.db.models import Call, TranscriptSegment, CallStatus

logger = logging.getLogger(__name__)

router = APIRouter()

# Lazy-init services
_deepgram: Optional[DeepgramService] = None
_gemini: Optional[GeminiService] = None
_tts: Optional[OpenAITTSService] = None


def get_deepgram() -> DeepgramService:
    global _deepgram
    if _deepgram is None:
        _deepgram = DeepgramService(settings.deepgram_api_key)
    return _deepgram


def get_gemini() -> GeminiService:
    global _gemini
    if _gemini is None:
        _gemini = GeminiService(settings.google_gemini_api_key)
    return _gemini


def get_tts() -> OpenAITTSService:
    global _tts
    if _tts is None:
        _tts = OpenAITTSService(settings.openai_api_key)
    return _tts


@router.websocket("/stream")
async def twilio_media_stream(websocket: WebSocket):
    """
    Twilio connects here for bidirectional media stream.
    Expects: connected, start (streamSid, callSid, customParameters), media (payload base64), stop.
    Sends: media (base64 mulaw), mark, clear.
    """
    await websocket.accept()
    stream_sid: Optional[str] = None
    call_sid: Optional[str] = None
    call_id: Optional[int] = None
    custom_params: dict = {}
    audio_queue: asyncio.Queue = asyncio.Queue()
    deepgram_done = asyncio.Event()
    conversation: Optional[ConversationManager] = None
    gemini = get_gemini()
    tts = get_tts()
    deepgram = get_deepgram()

    async def send_media(stream_id: str, payload_b64: str):
        try:
            await websocket.send_json({
                "event": "media",
                "streamSid": stream_id,
                "media": {"payload": payload_b64},
            })
        except Exception as e:
            logger.warning("Send media error: %s", e)

    async def send_mark(stream_id: str, name: str):
        try:
            await websocket.send_json({
                "event": "mark",
                "streamSid": stream_id,
                "mark": {"name": name},
            })
        except Exception as e:
            logger.warning("Send mark error: %s", e)

    async def send_clear(stream_id: str):
        try:
            await websocket.send_json({"event": "clear", "streamSid": stream_id})
        except Exception as e:
            logger.warning("Send clear error: %s", e)

    async def audio_chunk_generator():
        while True:
            chunk = await audio_queue.get()
            if chunk is None:
                break
            yield chunk

    def on_transcript(text: str, is_final: bool):
        if conversation:
            conversation.push_user_text(text, is_final)

    def on_utterance_end():
        async def run_llm_and_tts():
            if not conversation or not stream_sid:
                return
            reply = await conversation.on_utterance_end(
                lambda msgs, state, name: gemini.chat(msgs, state, name)
            )
            if reply and conversation.get_state() != ConversationState.ENDED.value:
                await tts.synthesize_to_mulaw_stream(
                    reply,
                    stream_sid,
                    send_media,
                    send_mark,
                )
                conversation.advance_state_after_reply()

        asyncio.create_task(run_llm_and_tts())

    async def run_deepgram():
        try:
            async def chunks():
                async for c in audio_chunk_generator():
                    yield c
            await deepgram.stream_transcribe(
                chunks(),
                on_transcript=on_transcript,
                on_utterance_end=on_utterance_end,
            )
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.exception("Deepgram task error: %s", e)
        finally:
            deepgram_done.set()

    deepgram_task: Optional[asyncio.Task] = None

    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            event = msg.get("event")

            if event == "connected":
                pass
            elif event == "start":
                start = msg.get("start", {})
                stream_sid = start.get("streamSid") or msg.get("streamSid")
                call_sid = start.get("callSid")
                custom_params = start.get("customParameters") or {}
                candidate_name = custom_params.get("candidateName") or custom_params.get("FirstName")
                # Create call record
                async with async_session() as session:
                    call = Call(
                        twilio_call_sid=call_sid,
                        candidate_name=candidate_name,
                        candidate_id=custom_params.get("candidateId"),
                        candidate_phone=custom_params.get("candidatePhone"),
                        status=CallStatus.in_progress.value,
                    )
                    session.add(call)
                    await session.commit()
                    await session.refresh(call)
                    call_id = call.id
                conversation = ConversationManager(candidate_name=candidate_name)

                # Log transcript turns to DB
                def on_turn(turn):
                    if call_id and turn.is_final:
                        asyncio.create_task(save_segment(call_id, turn.role, turn.text))

                conversation.set_turn_callback(on_turn)

                # Initial greeting
                greeting = gemini.chat(
                    [{"role": "user", "content": "[Call just started]"}],
                    "greeting",
                    candidate_name,
                )
                conversation.push_agent_text(greeting)
                if stream_sid:
                    await tts.synthesize_to_mulaw_stream(
                        greeting,
                        stream_sid,
                        send_media,
                        send_mark,
                    )
                conversation.advance_state_after_reply()

                # Start Deepgram consumer
                deepgram_task = asyncio.create_task(run_deepgram())

            elif event == "media":
                media = msg.get("media", {})
                payload = media.get("payload")
                if payload and stream_sid:
                    try:
                        chunk = base64.b64decode(payload)
                        await audio_queue.put(chunk)
                    except Exception as e:
                        logger.warning("Decode media error: %s", e)

            elif event == "stop":
                break

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.exception("Twilio WS error: %s", e)
    finally:
        await audio_queue.put(None)
        if deepgram_task:
            deepgram_task.cancel()
            try:
                await asyncio.wait_for(deepgram_task, timeout=5.0)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass
        if conversation:
            conversation.flush_user_buffer()
        # Post-call: summary and update call record
        if call_id:
            await finalize_call(call_id, conversation, gemini)
        if stream_sid:
            try:
                await websocket.close()
            except Exception:
                pass


async def save_segment(call_id: int, role: str, text: str):
    try:
        async with async_session() as session:
            session.add(TranscriptSegment(call_id=call_id, role=role, text=text))
            await session.commit()
    except Exception as e:
        logger.warning("Save segment error: %s", e)


async def finalize_call(
    call_id: int,
    conversation: Optional[ConversationManager],
    gemini: GeminiService,
):
    try:
        async with async_session() as session:
            from sqlalchemy import select
            result = await session.execute(select(Call).where(Call.id == call_id))
            call = result.scalar_one_or_none()
            if not call:
                return
            call.status = CallStatus.completed.value
            call.ended_at = datetime.utcnow()
            if call.started_at:
                delta = call.ended_at - call.started_at
                call.duration_seconds = int(delta.total_seconds())
            if conversation:
                segments = conversation.get_transcript_for_summary()
                call.summary = gemini.generate_summary(segments)
            await session.commit()
    except Exception as e:
        logger.exception("Finalize call error: %s", e)
