# ATS AI Calling System – Deployment Guide

## Prerequisites

- Docker and Docker Compose
- Twilio account (Voice, Media Streams)
- API keys: Deepgram, Google Gemini, OpenAI

## 1. Environment

Copy `.env.example` to `.env` and set:

- `DATABASE_URL` – PostgreSQL (use `postgresql+asyncpg://...` or `postgresql://...`; app will convert to asyncpg)
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_TWIML_APP_SID`
- `DEEPGRAM_API_KEY`
- `GOOGLE_GEMINI_API_KEY`
- `OPENAI_API_KEY`
- `BASE_URL` – public URL of this app (e.g. `https://your-domain.com`) for Twilio WebSocket URL

## 2. Run with Docker Compose

```bash
docker-compose up -d
```

- App: http://localhost:8000  
- API docs: http://localhost:8000/docs  
- WebSocket URL for Twilio: `wss://<BASE_URL>/api/voice/stream`

## 3. Database migrations

Migrations run via Alembic. With app and DB running:

```bash
# From project root, with .env loaded
docker-compose exec app alembic upgrade head
```

Or run Alembic locally with the same `DATABASE_URL`.

## 4. Twilio configuration

1. **TwiML App**  
   Create a TwiML App in Twilio Console and set the Voice URL to your WebSocket URL:
   - Voice Request URL: `wss://<your-base-url>/api/voice/stream`
   - Method: GET (WebSocket)

2. **Outbound call**  
   Use Twilio REST to create a call that uses this TwiML App and opens a **bidirectional** Media Stream, e.g.:

   ```xml
   <Response>
     <Connect>
       <Stream url="wss://<your-base-url>/api/voice/stream">
         <Parameter name="candidateName" value="Jane" />
         <Parameter name="candidateId" value="123" />
         <Parameter name="candidatePhone" value="+15551234567" />
       </Stream>
     </Connect>
   </Response>
   ```

   The WebSocket handler reads `customParameters` from the Twilio `start` message (`candidateName`, `candidateId`, `candidatePhone`) and stores them on the call record.

3. **Base URL**  
   In production, `BASE_URL` must be a public HTTPS URL. Use a reverse proxy (e.g. nginx) or a tunnel (e.g. ngrok) and set `BASE_URL` accordingly so Twilio can reach `wss://<BASE_URL>/api/voice/stream`.

## 5. Health and APIs

- **Health:** `GET /health` → `{"status": "ok"}`
- **Calls list:** `GET /api/calls?limit=50&offset=0`
- **Call detail (with transcript):** `GET /api/calls/{call_id}`

## 6. Maintenance

- **Logs:** `docker-compose logs -f app`
- **Restart:** `docker-compose restart app`
- **Rebuild:** `docker-compose up -d --build`

## 7. TCPA / compliance

- Ensure consent and Do Not Call handling are implemented in your ATS and call flow.
- This service logs calls and transcripts; implement retention and privacy policies as required.
