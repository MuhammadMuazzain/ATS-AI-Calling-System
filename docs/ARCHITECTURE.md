# ATS AI Calling System – Architecture

## Overview

- **Twilio** streams inbound/outbound audio over a **WebSocket** (Media Streams).
- **This app** accepts the WebSocket at `/api/voice/stream`, receives base64 mulaw 8 kHz chunks, runs **Deepgram** (Nova-2) for real-time STT, **Gemini** for the “brain,” and **OpenAI TTS** for responses; it sends mulaw back to Twilio and stores call metadata and transcript in **PostgreSQL**.

## Flow

1. Twilio connects to `wss://<host>/api/voice/stream` and sends `connected`, then `start` (streamSid, callSid, customParameters).
2. App creates a `Call` row, starts a **Deepgram** WebSocket that consumes the same audio (decoded from base64).
3. App sends an initial **greeting** (Gemini → OpenAI TTS → mulaw → Twilio media + mark).
4. For each Twilio `media` message: decode payload → push to queue → Deepgram consumes and emits transcripts and **utterance end** (VAD).
5. On **utterance end**: conversation manager gets next reply from Gemini, sends to OpenAI TTS, sends mulaw to Twilio.
6. Conversation state: **greeting** → **qualifying** (e.g. 2 turns) → **closing** → **ended**.
7. On Twilio `stop`: flush transcript, generate **post-call summary** (Gemini), update `Call` (status, duration, summary) and store transcript segments.

## Components

| Component        | Role |
|-----------------|------|
| FastAPI          | HTTP + WebSocket server |
| Twilio WebSocket | Receive/send media; decode base64 mulaw |
| Deepgram         | Live STT (mulaw 8 kHz), interim + final + utterance end |
| Gemini           | Greeting, qualifying, closing replies; post-call summary |
| OpenAI TTS       | Reply speech → PCM 24k → resample to 8k → mulaw → Twilio |
| ConversationManager | State machine, message history, VAD-driven turns |
| PostgreSQL       | Calls, transcript_segments |

## Database

- **calls**: twilio_call_sid, candidate_*, status, started_at, ended_at, duration_seconds, summary, outcome, recording_url.
- **transcript_segments**: call_id, role (user/agent), text, created_at, confidence.

## API

- `GET /health` – health check
- `GET /api/calls` – list calls (query: limit, offset, candidate_id, status)
- `GET /api/calls/{id}` – call detail + full transcript
- `WS /api/voice/stream` – Twilio Media Stream (bidirectional)
