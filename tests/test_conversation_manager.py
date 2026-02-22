"""Tests for ConversationManager."""

import pytest
from app.services.conversation_manager import ConversationManager, ConversationState, ConversationTurn


def test_initial_state():
    cm = ConversationManager(candidate_name="Jane")
    assert cm.get_state() == "greeting"
    assert cm.messages == []


def test_push_user_text_buffers_until_final():
    cm = ConversationManager()
    cm.push_user_text("Hello", is_final=False)
    assert len(cm.messages) == 0
    cm.push_user_text(" there", is_final=True)
    assert len(cm.messages) == 1
    assert cm.messages[0]["role"] == "user"
    assert cm.messages[0]["content"] == "Hello there"


def test_push_agent_text():
    cm = ConversationManager()
    cm.push_agent_text("Hi, how can I help?")
    assert len(cm.messages) == 1
    assert cm.messages[0]["role"] == "agent"
    assert cm.messages[0]["content"] == "Hi, how can I help?"


def test_advance_state_after_reply():
    cm = ConversationManager()
    assert cm.get_state() == "greeting"
    cm.advance_state_after_reply()
    assert cm.get_state() == "qualifying"
    cm.advance_state_after_reply()
    assert cm._qualifying_turns == 1
    cm.advance_state_after_reply()
    assert cm._qualifying_turns == 2
    cm.advance_state_after_reply()
    assert cm.get_state() == "closing"
    cm.advance_state_after_reply()
    assert cm.get_state() == "ended"


def test_get_transcript_for_summary():
    cm = ConversationManager()
    cm.messages = [
        {"role": "user", "content": "Hi"},
        {"role": "agent", "content": "Hello!"},
    ]
    out = cm.get_transcript_for_summary()
    assert out == [{"role": "user", "text": "Hi"}, {"role": "agent", "text": "Hello!"}]


def test_flush_user_buffer():
    cm = ConversationManager()
    cm._current_user_buffer = ["Hello", " world"]
    cm.flush_user_buffer()
    assert cm._current_user_buffer == []
    assert len(cm.messages) == 1
    assert cm.messages[0]["content"] == "Hello world"
