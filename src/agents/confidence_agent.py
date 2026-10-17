import logging

from livekit.agents import Agent, ChatContext, ChatMessage

from src.agents.prompts import INSTRUCTIONS
from src.services.confidence_service import ConfidenceService

logger = logging.getLogger(__name__)


class ConfidenceAwareAgent(Agent):
    def __init__(self, confidence_service: ConfidenceService):
        super().__init__(instructions=INSTRUCTIONS)
        self.confidence_service = confidence_service

    async def on_user_turn_completed(self, turn_ctx: ChatContext, new_message: ChatMessage) -> None:
        # livekit already averages confidence over all final segments of the turn,
        # no need to listen to stt events ourselves
        confidence = self.confidence_service.resolve(new_message.transcript_confidence)
        if confidence is None:
            return

        level = self.confidence_service.classify(confidence)

        # separate system message instead of the user's text, so it can't be spoofed.
        # turn_ctx is a copy, the note won't end up in the chat history
        turn_ctx.add_message(role="system", content=self.confidence_service.build_note(confidence, level))

        logger.info(
            "user said %r (confidence=%.2f, level=%s%s)",
            new_message.text_content,
            confidence,
            level.value,
            ", forced" if self.confidence_service.forced_confidence is not None else "",
        )
