from livekit.agents import ChatContext, ChatMessage

from src.agents.confidence_agent import ConfidenceAwareAgent
from src.services.confidence_service import ConfidenceService


async def run_turn(agent: ConfidenceAwareAgent, message: ChatMessage) -> ChatContext:
    turn_ctx = ChatContext()
    await agent.on_user_turn_completed(turn_ctx, new_message=message)
    # livekit inserts the user message after the hook, ordered by created_at
    turn_ctx.insert(message)
    return turn_ctx


def spoken(text: str, confidence: float) -> ChatMessage:
    return ChatMessage(role="user", content=[text], transcript_confidence=confidence)


class TestOnUserTurnCompleted:
    async def test_note_after_user_message(self, confidence_service):
        message = spoken("I need help with my order", 0.42)
        ctx = await run_turn(ConfidenceAwareAgent(confidence_service), message)

        user, note = ctx.items
        assert user is message
        assert user.content == ["I need help with my order"]
        assert note.role == "system"
        assert "0.42 (low)" in note.text_content

    async def test_uses_turn_average(self, confidence_service):
        # average of segments 0.30 and 0.97
        ctx = await run_turn(ConfidenceAwareAgent(confidence_service), spoken("I need help with my order", 0.635))
        assert "0.64 (medium)" in ctx.items[-1].text_content

    async def test_turns_are_independent(self, confidence_service):
        agent = ConfidenceAwareAgent(confidence_service)
        await run_turn(agent, spoken("first", 0.97))
        ctx = await run_turn(agent, spoken("second", 0.30))
        assert "0.30 (low)" in ctx.items[-1].text_content

    async def test_forced_confidence(self):
        service = ConfidenceService(low_threshold=0.6, high_threshold=0.8, forced_confidence=0.35)
        ctx = await run_turn(ConfidenceAwareAgent(service), spoken("hello", 0.99))
        assert "0.35 (low)" in ctx.items[-1].text_content

    async def test_no_confidence_no_note(self, confidence_service):
        message = ChatMessage(role="user", content=["hello"])
        ctx = await run_turn(ConfidenceAwareAgent(confidence_service), message)
        assert ctx.items == [message]
