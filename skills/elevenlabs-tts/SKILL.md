---
name: elevenlabs-tts
description: Generate speech and voiceover audio from text using the ElevenLabs API. Use when the user asks for ElevenLabs/11labs text-to-speech, narration, AI voice, voice IDs, or testing ElevenLabs API access.
---

# ElevenLabs TTS

Use this skill to generate audio files from text through ElevenLabs.

## Workflow

1. Confirm `ELEVENLABS_API_KEY` is available in the shell environment. Never print or expose the key.
   The scripts also read `ELEVENLABS_API_KEY_FILE` or `~/.config/elevenlabs/api_key` when the env var is absent.
2. If the user has not chosen a voice, list available voices:

```bash
node skills/elevenlabs-tts/scripts/list-voices.mjs
```

3. Generate speech:

```bash
node skills/elevenlabs-tts/scripts/tts.mjs \
  --text "Hello, this is an ElevenLabs API test." \
  --output outputs/elevenlabs/test.mp3
```

4. Return the output file path and any useful request metadata printed by the script.

## Defaults

- API key: `ELEVENLABS_API_KEY`
- API key file: `ELEVENLABS_API_KEY_FILE`, or `~/.config/elevenlabs/api_key`
- Voice: `ELEVENLABS_VOICE_ID`, or `JBFqnCBsd6RMkjVDRZzb` if unset
- Model: `ELEVENLABS_MODEL_ID`, or `eleven_multilingual_v2` if unset
- Output format: `ELEVENLABS_OUTPUT_FORMAT`, or `mp3_44100_128` if unset

Use `eleven_flash_v2_5` for low latency, `eleven_multilingual_v2` for stable long-form narration, and `eleven_v3` when expressiveness matters more than long request size.

For Chinese narration, prefer a voice whose accent/language matches the target content and pass `--language-code zh` when the selected model supports it.

## Scripts

- `scripts/tts.mjs`: text or file input to audio output.
- `scripts/list-voices.mjs`: lists voices available to the configured API key.

Run `node skills/elevenlabs-tts/scripts/tts.mjs --help` for all flags.

## Setup Reference

Read `references/setup.md` when the user needs help buying a plan, creating an API key, or choosing where to store credentials.

## Safety

- Treat API keys as secrets. Do not commit them or place them in browser/client-side code.
- Use server-side calls, local scripts, or managed secrets.
- Do not clone or synthesize a person's voice unless the user confirms they have the needed rights and consent.
