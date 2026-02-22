"""SQLAlchemy models for calls and transcripts."""

from datetime import datetime
from typing import Optional

from sqlalchemy import String, Text, DateTime, Enum as SQLEnum, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
import enum


class CallStatus(str, enum.Enum):
    initiated = "initiated"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"
    no_answer = "no_answer"


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    twilio_call_sid: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=True)
    candidate_id: Mapped[Optional[str]] = mapped_column(String(128), index=True, nullable=True)
    candidate_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    candidate_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    status: Mapped[str] = mapped_column(String(32), default=CallStatus.initiated.value)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[Optional[int]] = mapped_column(nullable=True)

    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    outcome: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)  # e.g. qualified, not_interested
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    transcript_segments: Mapped[list["TranscriptSegment"]] = relationship(
        "TranscriptSegment", back_populates="call", cascade="all, delete-orphan"
    )
    recording_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)

    role: Mapped[str] = mapped_column(String(16))  # 'agent' | 'user'
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    confidence: Mapped[Optional[float]] = mapped_column(nullable=True)

    call: Mapped["Call"] = relationship("Call", back_populates="transcript_segments")
