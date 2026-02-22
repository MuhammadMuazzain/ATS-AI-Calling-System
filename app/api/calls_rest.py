"""REST API for calls (list, get, trigger outbound)."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.db.models import Call, TranscriptSegment

router = APIRouter()


class CallOut(BaseModel):
    id: int
    twilio_call_sid: Optional[str]
    candidate_id: Optional[str]
    candidate_name: Optional[str]
    status: str
    started_at: datetime
    ended_at: Optional[datetime]
    duration_seconds: Optional[int]
    summary: Optional[str]
    outcome: Optional[str]

    class Config:
        from_attributes = True


class CallDetailOut(CallOut):
    transcript: list[dict]


@router.get("", response_model=list[CallOut])
async def list_calls(
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    candidate_id: Optional[str] = None,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(Call).order_by(Call.started_at.desc()).limit(limit).offset(offset)
    if candidate_id:
        q = q.where(Call.candidate_id == candidate_id)
    if status:
        q = q.where(Call.status == status)
    result = await db.execute(q)
    calls = result.scalars().all()
    return [CallOut.model_validate(c) for c in calls]


@router.get("/{call_id}", response_model=CallDetailOut)
async def get_call(call_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Call).where(Call.id == call_id))
    call = result.scalar_one_or_none()
    if not call:
        raise HTTPException(404, "Call not found")
    segs = await db.execute(
        select(TranscriptSegment).where(TranscriptSegment.call_id == call_id).order_by(TranscriptSegment.created_at)
    )
    segments = segs.scalars().all()
    transcript = [{"role": s.role, "text": s.text, "created_at": s.created_at.isoformat()} for s in segments]
    return CallDetailOut(
        **CallOut.model_validate(call).model_dump(),
        transcript=transcript,
    )
