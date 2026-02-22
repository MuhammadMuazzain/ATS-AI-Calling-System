"""Voice Activity Detection - uses Deepgram utterance_end as primary VAD."""

# We rely on Deepgram's built-in VAD (utterance_end_ms) for end-of-utterance detection.
# No additional VAD library is required for the conversation flow.
# If you need client-side VAD in the future, webrtcvad can be used on raw PCM.

__all__ = []
