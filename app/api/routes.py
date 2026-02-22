"""REST and WebSocket routes."""

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.api import twilio_ws, calls_rest

router = APIRouter()

router.include_router(twilio_ws.router, prefix="/voice", tags=["voice"])
router.include_router(calls_rest.router, prefix="/calls", tags=["calls"])
