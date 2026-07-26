# Voice Agent with STT Confidence Awareness

A LiveKit-based voice agent that reads the confidence score returned by
Deepgram's speech-to-text engine, forwards it to the LLM alongside the
transcript, and adjusts the assistant's response strategy based on how
confident the transcription actually was.

## Pipeline

```
User Speech → Deepgram (STT) → LLM (OpenAI) → ElevenLabs (TTS) → User
```

VAD (Silero) and turn-detection are used to determine end-of-utterance
boundaries; they are standard components of the LiveKit Agents pipeline and
are not part of the confidence-awareness logic itself.

## Stack

| Component        | Provider              |
|-------------------|------------------------|
| Real-time transport | LiveKit Cloud (free tier) |
| STT               | Deepgram (`nova-3`)    |
| LLM               | OpenAI (`gpt-4o-mini`) |
| TTS               | ElevenLabs             |
| VAD / Turn detection | Silero / LiveKit multilingual turn detector |

Any of the LLM/TTS providers can be swapped for a different one supported
by `livekit-plugins-*` without touching the confidence-handling logic — see
"Architecture notes" below.

## Project Structure

```
.
├── agent.py            # Agent implementation and entrypoint
├── requirements.txt
├── .env.example         # Template for required environment variables
└── README.md
```

## Prerequisites

- Python 3.12
- Accounts and API keys for: LiveKit Cloud, Deepgram, OpenAI (or another
  LLM provider), ElevenLabs

## Setup

1. Clone the repository and create a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Copy the environment template and fill in your credentials:

   ```bash
   cp .env.example .env
   ```

## Obtaining API Keys

**LiveKit Cloud** (real-time transport, free tier is sufficient)
1. Sign up at https://cloud.livekit.io/ and create a project.
2. Go to **Settings → API Keys**, create a key, and copy the key + secret
   immediately (the secret is shown only once).
3. Copy the project's WebSocket URL from **Settings → General**
   (`wss://<project>.livekit.cloud`).

**Deepgram** (STT)
1. Sign up at https://deepgram.com/ (free credits included).
2. Create an API key from the console's **API Keys** section.

**OpenAI** (LLM)
1. Sign up at https://platform.openai.com/.
2. Create an API key under **API Keys**.

**ElevenLabs** (TTS)
1. Sign up at https://elevenlabs.io/ (free tier includes credits).
2. Create an API key under **Profile → API Keys**.
3. **Important:** make sure the key has the `text_to_speech` permission
   enabled — keys created in restricted mode by default will fail with
   `missing_permissions` at runtime.

Fill in `.env`:

```
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
DEEPGRAM_API_KEY=
OPENAI_API_KEY=
ELEVEN_API_KEY=
```

Note: the ElevenLabs plugin reads `ELEVEN_API_KEY`, not
`ELEVENLABS_API_KEY` — a naming inconsistency worth flagging since it's a
common source of a silent misconfiguration.

## Running the Agent

Download the turn-detection model weights once, before the first run:

```bash
python -m livekit.agents download-files
```

Run in console mode — talks to your machine's microphone/speakers directly,
no browser client required:

```bash
python agent.py console
```

Alternatively, run in dev mode and connect through LiveKit's hosted test
client (**Agents Playground**, https://agents-playground.livekit.io/):

```bash
python agent.py dev
```

## How STT Confidence Is Passed to the LLM

Deepgram returns a `confidence` value (0.0–1.0) on every final transcript
alternative. The agent intercepts this by overriding `Agent.stt_node`,
which wraps — rather than replaces — the base STT pipeline, so VAD and
turn-detection integration provided by the framework are preserved. The
extracted confidence is cached on the agent instance.

Immediately before the transcript is handed to the LLM, the
`on_user_turn_completed` hook rewrites the message content to prepend the
confidence value, e.g.:

```
[STT confidence: 0.42] I need help with my order
```

The system prompt instructs the model to treat confidence above `0.8` as a
normal request, and confidence below `0.6` as a signal to ask the user to
repeat or clarify — without ever exposing the raw number to the user.

## Example Interactions

The following are actual log excerpts captured from a `python agent.py
console` session, using the real microphone input and Deepgram's live
scoring — not fabricated.

### High confidence

```
STT final transcript: 'I need help with my order.' (confidence=1.00)
Passed to LLM: '[STT confidence: 1.00] I need help with my order.'
Assistant: "Sure! What specific help do you need with your order?"
```

```
STT final transcript: 'How are you?' (confidence=0.91)
Passed to LLM: '[STT confidence: 0.91] How are you?'
Assistant: "I'm doing well, thank you! How about you?"
```

In both cases confidence exceeded the `0.8` threshold, and the agent
answered the request directly, as expected.

### Low confidence (demo mode)

Deepgram's `nova-3` model proved highly robust to unclear pronunciation,
fast speech, and moderate background noise on the available hardware — in
practice it was not possible to reliably drive the confidence score below
the `0.6` threshold through natural microphone input alone. This is an
expected characteristic of a modern STT model, not a defect in the
confidence-extraction logic.

To demonstrate the low-confidence branch of the agent's behavior
end-to-end, the code includes a `DEMO_FORCE_LOW_CONFIDENCE` flag in
`agent.py` that overrides the real Deepgram score with a fixed value
(`0.35`) on every turn. **This flag is `False` by default** and only needs
to be flipped to `True` to reproduce the example below; the extraction and
propagation logic (`stt_node` → `on_user_turn_completed`) is exactly the
same code path used for the high-confidence examples above — only the
input value is substituted.

```
STT final transcript: 'I need help with my order.' (confidence=0.35, forced via DEMO_FORCE_LOW_CONFIDENCE)
Passed to LLM: '[STT confidence: 0.35] I need help with my order.'
Assistant: "Sorry, I may have misunderstood you — could you please repeat that?"
```

This confirms the full behavior contract required by the assignment:
confidence above `0.8` → normal response; confidence below `0.6` → the
agent asks for clarification instead of guessing.

## Architecture Notes

- **Provider-agnostic composition.** `AgentSession` receives STT/LLM/TTS
  as constructor arguments (dependency injection), so any of them can be
  swapped for another `livekit-plugins-*` implementation without changing
  `ConfidenceAwareAgent`.
- **Non-invasive STT interception.** `stt_node` wraps
  `Agent.default.stt_node` rather than reimplementing it, preserving the
  framework's VAD/turn-detection behavior.
- **Single point of context mutation.** Confidence is injected into the
  LLM context in exactly one place (`on_user_turn_completed`), keeping the
  prompt-augmentation logic centralized and easy to audit.
- **Known limitation.** The confidence value is held in a single mutable
  instance attribute (`_last_confidence`), which is correct for the
  current sequential, single-speaker turn model but would need to be
  revisited if concurrent turn processing is introduced.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ImportError: cannot import name 'run_app'` | Make sure `run_app` is imported as `cli.run_app` from `livekit.agents` (`from livekit.agents import cli`), not from `aiohttp.web` — an unrelated package with a same-named function. |
| `RuntimeError: ... model_q8.onnx` | Run `python -m livekit.agents download-files` before the first launch. |
| `ElevenLabs API key is required` | Verify the env var is named `ELEVEN_API_KEY`, not `ELEVENLABS_API_KEY`. |
| `missing_permissions` from ElevenLabs | The API key lacks the `text_to_speech` scope — regenerate it with full/unrestricted permissions. |
