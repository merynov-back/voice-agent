"""
A voice agent that adds Deepgram's STT confidence score to each user message.
This allows the LLM to change its behavior based on how clearly it understood the user.

Pipeline: User Speech -> Deepgram (STT) -> LLM -> ElevenLabs (TTS) -> User
"""

import logging

from dotenv import load_dotenv

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    ChatContext,
    ChatMessage,
    WorkerOptions,
    cli,
    stt,
)
from livekit.plugins import deepgram, openai, elevenlabs, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

load_dotenv()
logger = logging.getLogger("confidence-agent")

# Behavior thresholds. These are constants for this demo, but in production,
# you would pass them into the Agent class for easier testing and configuration.
HIGH_CONFIDENCE_THRESHOLD = 0.8
LOW_CONFIDENCE_THRESHOLD = 0.6

# Demo flag for testing. Deepgram's nova-3 model is highly accurate, so it's
# hard to naturally trigger low confidence scores. Setting this to True forces a
# low score on every turn to test the "ask to repeat" logic.
# Set to False for normal operation.
DEMO_FORCE_LOW_CONFIDENCE = False
DEMO_LOW_CONFIDENCE_VALUE = 0.35


class ConfidenceAwareAgent(Agent):
    """
    An agent that prepends Deepgram's confidence score to the user's message.
    This lets the LLM decide whether to reply normally or ask the user to repeat.
    """

    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "You are a helpful voice assistant. "
                "Each user message you receive will be annotated with an STT "
                "confidence score in square brackets, like: "
                "'[STT confidence: 0.42] I need help with my order'. "
                "This score tells you how sure the speech recognizer is about "
                "what the user said (0.0 = not sure at all, 1.0 = fully sure). "
                f"If the confidence is below {LOW_CONFIDENCE_THRESHOLD}, do NOT "
                "try to guess what the user meant — politely ask them to repeat "
                "or clarify what they said. "
                f"If the confidence is above {HIGH_CONFIDENCE_THRESHOLD}, respond "
                "normally to the request. "
                "Never mention the raw confidence number itself to the user, "
                "just adjust your behavior based on it. "
                "Keep answers short and conversational, since this is a voice call."
            ),
        )
        # Stores the confidence score of the latest transcript.
        # This approach works well for a standard turn-by-turn conversation, but
        # might need updates if you add support for concurrent turn processing.
        self._last_confidence: float | None = None

    async def stt_node(self, audio, model_settings):
        # Wrap the default STT node to keep the base Agent's turn detection working.
        # We only check FINAL_TRANSCRIPT events because interim results don't have
        # reliable confidence scores.
        async for event in Agent.default.stt_node(self, audio, model_settings):
            if event.type == stt.SpeechEventType.FINAL_TRANSCRIPT and event.alternatives:
                self._last_confidence = event.alternatives[0].confidence

                if DEMO_FORCE_LOW_CONFIDENCE:
                    self._last_confidence = DEMO_LOW_CONFIDENCE_VALUE

                logger.info(
                    "STT final transcript: %r (confidence=%.2f)",
                    event.alternatives[0].text,
                    self._last_confidence,
                )
            yield event

    async def on_user_turn_completed(
        self, turn_ctx: ChatContext, new_message: ChatMessage
    ) -> None:
        # Runs right before sending the user's message to the LLM.
        # This is where we inject the confidence score into the prompt context.
        confidence = self._last_confidence
        if confidence is None:
            return

        original_text = new_message.text_content or ""
        new_message.content = [f"[STT confidence: {confidence:.2f}] {original_text}"]
        logger.info("Passed to LLM: %s", new_message.content)


async def entrypoint(ctx: JobContext) -> None:
    await ctx.connect()

    session = AgentSession(
        vad=silero.VAD.load(),
        stt=deepgram.STT(model="nova-3", language="en-US"),
        llm=openai.LLM(model="gpt-4o-mini"),
        tts=elevenlabs.TTS(),
        turn_detection=MultilingualModel(),
    )

    await session.start(
        agent=ConfidenceAwareAgent(),
        room=ctx.room,
    )

    await session.generate_reply(
        instructions="Greet the user briefly and ask how you can help."
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))