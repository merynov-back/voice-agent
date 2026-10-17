from livekit.agents import AgentServer, AgentSession, JobContext, cli, inference
from livekit.plugins import deepgram, elevenlabs, openai, silero

from src.agents.confidence_agent import ConfidenceAwareAgent
from src.agents.prompts import GREETING
from src.config import settings
from src.services.confidence_service import ConfidenceService

server = AgentServer(
    ws_url=settings.LIVEKIT_URL,
    api_key=settings.LIVEKIT_API_KEY,
    api_secret=settings.LIVEKIT_API_SECRET,
)


@server.rtc_session()
async def entrypoint(ctx: JobContext) -> None:
    session = AgentSession(
        vad=silero.VAD.load(),
        stt=deepgram.STT(model="nova-3", language=settings.STT_LANGUAGE, api_key=settings.DEEPGRAM_API_KEY),
        llm=openai.LLM(model=settings.LLM_MODEL, api_key=settings.OPENAI_API_KEY),
        tts=elevenlabs.TTS(api_key=settings.ELEVEN_API_KEY),
        turn_handling={
            "turn_detection": inference.TurnDetector(
                api_key=settings.LIVEKIT_API_KEY,
                api_secret=settings.LIVEKIT_API_SECRET,
            ),
            # the confidence note changes the context on every turn, so a preemptive reply
            # would be thrown away anyway. Disabled to avoid paying for an extra LLM call
            "preemptive_generation": {"enabled": False},
        },
    )

    confidence_service = ConfidenceService(
        low_threshold=settings.CONFIDENCE_LOW_THRESHOLD,
        high_threshold=settings.CONFIDENCE_HIGH_THRESHOLD,
        forced_confidence=settings.DEMO_FORCE_CONFIDENCE,
    )

    await session.start(agent=ConfidenceAwareAgent(confidence_service), room=ctx.room)
    await session.generate_reply(instructions=GREETING)


if __name__ == "__main__":
    cli.run_app(server)
