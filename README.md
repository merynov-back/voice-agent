# Voice Agent

A LiveKit voice agent that knows how well it heard you.

Deepgram returns a confidence score with every transcript. This agent passes that score to the LLM on every turn and changes its behavior based on it: if the speech was recognized poorly, it asks the user to repeat; if it's borderline, it confirms what it understood first; if it's clear, it just answers.

**Stack:** LiveKit Agents 1.8 · Deepgram nova-3 (STT) · OpenAI gpt-4o-mini (LLM) · ElevenLabs (TTS) · Silero VAD · pydantic-settings · pytest

---

## Contents

- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Getting API keys](#getting-api-keys)
- [Configuration](#configuration)
- [Running](#running)
- [Examples](#examples)
- [Design decisions](#design-decisions)
- [Tests](#tests)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)

---

## How it works

```
                 ┌──────────────────────────── confidence ───────────────────────────┐
                 │                                                                   ▼
User speech ──► Deepgram STT ──► transcript ──► on_user_turn_completed ──► LLM ──► ElevenLabs TTS ──► User
                                                        │
                                                ConfidenceService
                                             low / medium / high + hint
```

1. Deepgram returns a confidence for every final transcript segment. One phrase with a short pause often comes in as several segments, and LiveKit averages them into `ChatMessage.transcript_confidence`.
2. Right before the turn goes to the LLM, the `on_user_turn_completed` hook asks `ConfidenceService` to classify the score:

   | Confidence | Level | Agent behavior |
   |---|---|---|
   | `< 0.6` | low | doesn't guess, asks the user to repeat |
   | `0.6 – 0.8` | medium | answers, but first confirms what it understood |
   | `>= 0.8` | high | answers normally |

3. The level and a short instruction are added to the LLM context as a separate system message, right after the user's message. The user's text itself is never modified.

Thresholds are configurable, see [Configuration](#configuration).

---

## Quick start

Requires Python 3.12.

```bash
git clone https://github.com/merynov-back/voice-agent.git
cd voice-agent

python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # fill in your keys
python -m src.main download-files  # once, downloads VAD and turn detector models
python -m src.main console         # talk to the agent through your mic and speakers
```

---

## Getting API keys

**LiveKit Cloud** (the free tier is enough)
1. Sign up at https://cloud.livekit.io/ and create a project.
2. **Settings → API Keys**: create a key and copy the key and secret right away, the secret is shown only once.
3. **Settings → General**: copy the WebSocket URL (`wss://<project>.livekit.cloud`).

**Deepgram:** sign up at https://deepgram.com/ (free credits included) and create a key in **API Keys**.

**OpenAI:** create a key at https://platform.openai.com/ → **API Keys**.

**ElevenLabs:** sign up at https://elevenlabs.io/ and create a key in **Profile → API Keys**. Make sure the key has the `text_to_speech` permission, otherwise the first reply fails with `missing_permissions`.

---

## Configuration

All settings are read from `.env` (see [.env.example](.env.example)).

| Variable | Required | Default | Description |
|---|---|---|---|
| `LIVEKIT_URL` | yes | | LiveKit project WebSocket URL |
| `LIVEKIT_API_KEY` | yes | | LiveKit API key |
| `LIVEKIT_API_SECRET` | yes | | LiveKit API secret |
| `DEEPGRAM_API_KEY` | yes | | Deepgram key |
| `OPENAI_API_KEY` | yes | | OpenAI key |
| `ELEVEN_API_KEY` | yes | | ElevenLabs key. Note the name: `ELEVEN_`, not `ELEVENLABS_` |
| `STT_LANGUAGE` | no | `en-US` | Deepgram language, `multi` for multilingual |
| `LLM_MODEL` | no | `gpt-4o-mini` | OpenAI model |
| `CONFIDENCE_LOW_THRESHOLD` | no | `0.6` | Below this the agent asks to repeat |
| `CONFIDENCE_HIGH_THRESHOLD` | no | `0.8` | From this up the agent answers normally |
| `DEMO_FORCE_CONFIDENCE` | no | empty | Replaces the real score on every turn, for demos |

Settings are validated on startup. A missing key, a threshold outside `0.0–1.0` or a low threshold above the high one stops the agent right away with a clear error, instead of failing in the middle of a call.

---

## Running

```bash
python -m src.main console   # local mic and speakers, no browser needed
python -m src.main dev       # connect to LiveKit Cloud, talk via Agents Playground
python -m src.main start     # production mode
```

For `dev`, open https://agents-playground.livekit.io/ and connect to your project. You can also type in the Playground chat: typed messages have no STT confidence, so the agent treats them as exact and answers normally.

---

## Examples

Agent logs and replies for the phrase *"Can you book me a table for two at seven tonight?"*.

**Real confidence:**
```
user said 'Can you book me a table for two at seven tonight?' (confidence=1.00, level=high)
Agent: "Sure! Which restaurant would you like me to book the table at?"
```

**`DEMO_FORCE_CONFIDENCE=0.7`:**
```
user said 'Can you book me a table for two at seven tonight?' (confidence=0.70, level=medium, forced)
Agent: "Just to check, you want to book a table for two at seven tonight, right?"
```

**`DEMO_FORCE_CONFIDENCE=0.35`:**
```
user said 'Can you book me a table for two at seven tonight?' (confidence=0.35, level=low, forced)
Agent: "I didn’t catch that. Could you please repeat or rephrase what you said?"
```

nova-3 rarely drops below 0.9 on normal speech, even with fast speech or background noise, so the low and medium branches are easier to show with `DEMO_FORCE_CONFIDENCE`. The code path is the same, only the input value is replaced.

---

## Design decisions

**The level is decided in code, not by the LLM.** Giving the model a raw number and thresholds works most of the time, but right at the boundaries (exactly 0.6 or 0.8) its behavior becomes unpredictable. `ConfidenceService.classify` makes it deterministic and testable, and the LLM only gets a plain instruction.

**Confidence goes in a separate system message.** Prepending `[confidence: 0.42]` to the user's text would let anyone spoof it by saying or typing a fake label, and it would also pollute the chat history. The note is added to `turn_ctx`, which is a per-turn copy, so it only affects the current reply.

**Turn-level confidence comes from LiveKit.** LiveKit already averages confidence over all final segments of a turn. Catching STT events manually and keeping the last value would hide a badly recognized start of a phrase and could leak a stale value into the next turn.

**Typed messages are handled explicitly.** Text input bypasses STT, so there is no confidence. The prompt tells the model that a message without a note was typed and should be answered normally.

**Preemptive generation is disabled.** LiveKit can start generating a reply before the turn ends, but the confidence note changes the context every turn, so that early reply would always be discarded and the LLM call wasted.

**Layers.** `ConfidenceService` has no LiveKit dependencies, `ConfidenceAwareAgent` is a thin adapter over the framework hook, and `main.py` only wires everything together. Swapping the STT/LLM/TTS provider only touches `main.py`.

---

## Tests

```bash
pytest -v
```

The tests don't call any external API and don't need real keys.

| File | What it covers |
|---|---|
| `test_confidence_service.py` | levels and threshold boundaries, forced confidence, hint text |
| `test_config.py` | defaults, reading from env, validation errors |
| `test_confidence_agent.py` | the agent hook, message order in the context, turns don't leak into each other |

---

## Project structure

```
voice-agent/
├── src/
│   ├── main.py                     # Entry point: AgentServer and AgentSession setup
│   ├── config.py                   # Settings from .env
│   ├── agents/
│   │   ├── confidence_agent.py     # Agent with the on_user_turn_completed hook
│   │   └── prompts.py              # LLM instructions
│   └── services/
│       └── confidence_service.py   # Confidence levels and hints for the LLM
├── tests/
├── .env.example
├── pytest.ini
└── requirements.txt
```

---

## Troubleshooting

**`ValidationError ... Field required` on startup.** A key is missing in `.env`. The variable name is in the error message.

**ElevenLabs complains about the API key.** The variable must be named `ELEVEN_API_KEY`.

**`missing_permissions` from ElevenLabs.** The key doesn't have the `text_to_speech` permission. Create a new one with full access.

**`RuntimeError` about a missing model on startup.** Run `python -m src.main download-files`.

**`address already in use` on port 8081.** Another worker is already running, stop it first.
