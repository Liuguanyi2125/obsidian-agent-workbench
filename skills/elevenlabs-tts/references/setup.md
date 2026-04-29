# ElevenLabs Setup

Use official ElevenLabs pages for current plan and API details:

- Pricing: https://elevenlabs.io/pricing/api
- API keys: https://elevenlabs.io/app/settings/api-keys
- API authentication: https://elevenlabs.io/docs/api-reference/authentication
- Text to Speech API reference: https://elevenlabs.io/docs/api-reference/text-to-speech
- Text to Speech guide: https://elevenlabs.io/docs/overview/capabilities/text-to-speech

## API Key

1. Sign in to ElevenLabs.
2. Open the API Keys page.
3. Create a key scoped to the endpoints needed for the project.
4. Set a credit quota if the account supports it.
5. Store the key in the local shell environment or a secret manager:

```bash
export ELEVENLABS_API_KEY="replace-with-your-key"
```

Optional defaults:

```bash
export ELEVENLABS_VOICE_ID="JBFqnCBsd6RMkjVDRZzb"
export ELEVENLABS_MODEL_ID="eleven_multilingual_v2"
export ELEVENLABS_OUTPUT_FORMAT="mp3_44100_128"
```

For persistent local setup without putting secrets in this workbench:

```bash
mkdir -p ~/.config/elevenlabs
chmod 700 ~/.config/elevenlabs
printf '%s' "replace-with-your-key" > ~/.config/elevenlabs/api_key
chmod 600 ~/.config/elevenlabs/api_key
```

The bundled scripts read `ELEVENLABS_API_KEY` first, then `ELEVENLABS_API_KEY_FILE`, then `~/.config/elevenlabs/api_key`.

## Plan Selection

For occasional TTS tests, start with the smallest paid API plan that unlocks the needed output quality and commercial usage. Move up only when monthly character volume, voice cloning, higher-quality formats, or concurrency requires it.

Check current limits and prices on the official pricing page before subscribing; ElevenLabs changes plan details over time.
