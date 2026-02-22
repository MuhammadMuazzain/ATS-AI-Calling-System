"""Conversation state machine and VAD-driven flow for ATS calls."""

import asyncio
import enum
import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class ConversationState(str, enum.Enum):
    GREETING = "greeting"
    QUALIFYING = "qualifying"
    CLOSING = "closing"
    ENDED = "ended"


@dataclass
class ConversationTurn:
    role: str  # 'user' | 'agent'
    text: str
    is_final: bool = True


@dataclass
class ConversationManager:
    """
    Manages conversation state and buffers user input until utterance end (VAD).
    Invokes LLM and returns agent reply; caller is responsible for TTS and playback.
    """
    candidate_name: Optional[str] = None
    state: ConversationState = ConversationState.GREETING
    messages: list[dict[str, str]] = field(default_factory=list)
    _current_user_buffer: list[str] = field(default_factory=list)
    _qualifying_turns: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _on_turn: Optional[Callable[[ConversationTurn], None]] = field(default=None)

    def set_turn_callback(self, cb: Callable[[ConversationTurn], None]) -> None:
        self._on_turn = cb

    def get_state(self) -> str:
        return self.state.value

    def push_user_text(self, text: str, is_final: bool) -> None:
        if not text.strip():
            return
        self._current_user_buffer.append(text)
        if is_final and self._current_user_buffer:
            full = " ".join(self._current_user_buffer).strip()
            self._current_user_buffer.clear()
            self.messages.append({"role": "user", "content": full})
            if self._on_turn:
                self._on_turn(ConversationTurn(role="user", text=full, is_final=True))

    def push_agent_text(self, text: str) -> None:
        self.messages.append({"role": "agent", "content": text})
        if self._on_turn:
            self._on_turn(ConversationTurn(role="agent", text=text, is_final=True))

    def get_transcript_for_summary(self) -> list[dict]:
        return [
            {"role": "user" if m.get("role") == "user" else "agent", "text": m.get("content", "")}
            for m in self.messages
        ]

    def advance_state_after_reply(self) -> None:
        """Call after each agent reply to possibly move to next phase."""
        if self.state == ConversationState.GREETING:
            self.state = ConversationState.QUALIFYING
        elif self.state == ConversationState.QUALIFYING:
            self._qualifying_turns += 1
            if self._qualifying_turns >= 2:
                self.state = ConversationState.CLOSING
        elif self.state == ConversationState.CLOSING:
            self.state = ConversationState.ENDED

    def force_state(self, state: ConversationState) -> None:
        self.state = state

    async def on_utterance_end(
        self,
        get_llm_reply: Callable[[list, str, Optional[str]], str],
    ) -> Optional[str]:
        """
        Called when VAD signals end of user utterance. If we have new user content,
        get LLM reply and return it; otherwise return None.
        """
        async with self._lock:
            if not self.messages:
                return None
            last = self.messages[-1]
            if last.get("role") != "user":
                return None
            state = self.get_state()
            if state == ConversationState.ENDED:
                return None
            reply = get_llm_reply(self.messages, state, self.candidate_name)
            self.push_agent_text(reply)
            return reply

    def flush_user_buffer(self) -> None:
        """Call on hangup or timeout to process any remaining buffered user text."""
        if self._current_user_buffer:
            full = " ".join(self._current_user_buffer).strip()
            self._current_user_buffer.clear()
            if full:
                self.messages.append({"role": "user", "content": full})
