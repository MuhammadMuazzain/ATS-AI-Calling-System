"""Google Gemini Flash 2.0 LLM service for conversation and summarization."""

import json
import logging
from typing import Any, Optional

import google.generativeai as genai

logger = logging.getLogger(__name__)


class GeminiService:
    """Gemini for chat responses and post-call summaries."""

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        self.api_key = api_key
        self.model_name = model
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model)

    def get_system_prompt(self, state: str, candidate_name: Optional[str] = None) -> str:
        base = """You are a friendly, professional AI recruiter making an outbound call for an ATS.
Keep responses brief (1-3 sentences) suitable for voice. Be natural and conversational.
Do not use markdown, bullet points, or long paragraphs."""
        if candidate_name:
            base += f"\nThe candidate's name is {candidate_name}. Use it when appropriate."
        if state == "greeting":
            base += "\nCurrent phase: Greeting. Say hello and confirm who you're speaking with. Ask if now is a good time."
        elif state == "qualifying":
            base += "\nCurrent phase: Qualifying. Ask about their job search status, desired role, and availability. Keep to 1-2 questions at a time."
        elif state == "closing":
            base += "\nCurrent phase: Closing. Summarize next steps, thank them, and say goodbye."
        return base

    def chat(
        self,
        messages: list[dict[str, str]],
        state: str,
        candidate_name: Optional[str] = None,
    ) -> str:
        """Return single assistant reply given conversation history and state."""
        system = self.get_system_prompt(state, candidate_name)
        contents = [system]
        for m in messages:
            role = "user" if m.get("role") == "user" else "model"
            contents.append(f"{role}: {m.get('content', m.get('text', ''))}")
        prompt = "\n".join(contents) + "\nmodel:"
        try:
            response = self._model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=150,
                    temperature=0.7,
                ),
            )
            text = (response.text or "").strip()
            return text
        except Exception as e:
            logger.exception("Gemini chat error: %s", e)
            return "I'm sorry, I didn't catch that. Could you repeat?"

    def generate_summary(
        self,
        transcript_segments: list[dict[str, Any]],
        outcome_hint: Optional[str] = None,
    ) -> str:
        """Generate post-call summary from transcript. Optionally pass outcome (e.g. qualified, not_interested)."""
        lines = []
        for s in transcript_segments:
            role = s.get("role", "unknown")
            text = s.get("text", "")
            lines.append(f"{role}: {text}")
        transcript_text = "\n".join(lines)
        prompt = f"""Based on this call transcript, write a short professional summary (2-4 sentences) for the ATS.
Include: who was called, main topics discussed, candidate's interest level, and any next steps.
{f'Outcome: {outcome_hint}' if outcome_hint else ''}

Transcript:
{transcript_text}

Summary:"""
        try:
            response = self._model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=300,
                    temperature=0.3,
                ),
            )
            return (response.text or "").strip()
        except Exception as e:
            logger.exception("Gemini summary error: %s", e)
            return "Summary could not be generated."
