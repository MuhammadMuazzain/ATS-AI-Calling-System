# ATS AI Calling System

AI-powered outbound calling for Applicant Tracking Systems. The system places automated calls to candidates, conducts structured conversations, and logs outcomes in your database.

## What It Does

- **Outbound calls** via Twilio Voice (WebSocket media streaming)
- **Real-time speech-to-text** (Deepgram) and **AI conversation** (LLM)
- **Text-to-speech** for natural agent responses
- **Structured flow**: greeting → qualifying questions → closing
- **Call logging**: transcripts and post-call summaries stored in PostgreSQL

## Tech Stack

- **Voice**: Twilio (Media Streams)
- **STT**: Deepgram Nova-2
- **AI**: Google Gemini 2.0 Flash
- **TTS**: OpenAI
- **Backend**: Python, FastAPI, PostgreSQL
- **Deployment**: Docker

## Deliverables

- FastAPI application with WebSocket handling for Twilio
- Integrations for Deepgram, Gemini, and OpenAI TTS
- Conversation state management and VAD-driven turn-taking
- Database models and migrations for calls and transcripts
- Post-call summary generation
- Docker setup and documentation for deployment and maintenance

---

*Built by Muhammad Muazzain. Implementation and deployment details are provided separately Email me at: muhammadmuazzain07@gmail.com*
