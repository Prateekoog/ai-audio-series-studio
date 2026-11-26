"""Shared Gemini helper: API clients, a disk cache, and retry with backoff.
Scripts call generate_text() / generate_audio() / transcribe() instead of using the SDK directly."""
import hashlib
import json
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

import config

load_dotenv(config.ROOT / ".env")
if os.getenv("GEMINI_API_KEY", "your-key-here") == "your-key-here":
    raise SystemExit("GEMINI_API_KEY missing: copy .env.example to .env and paste your key.")


def make_client(api_version):
    return genai.Client(http_options=types.HttpOptions(
        api_version=api_version,
        timeout=config.TIMEOUT_SECONDS * 1000,             # SDK wants milliseconds
        retry_options=types.HttpRetryOptions(attempts=1),  # SDK's hidden retry off: our loop below is the only one
    ))


client = make_client(config.API_VERSION)          # text models (stable v1)
tts_client = make_client(config.TTS_API_VERSION)  # TTS + transcription (only served on v1beta)


def cache_path(kind, *parts, ext="json"):
    """Same inputs -> same file name. Changing a prompt changes the hash, so it's a fresh call."""
    key = hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:16]
    return config.CACHE_DIR / kind / f"{key}.{ext}"


def call_with_retry(fn):
    """Run fn(); on rate-limit (429) or server-busy (500/503/504) wait and retry with exponential backoff."""
    for attempt in range(config.MAX_RETRIES + 1):
        try:
            return fn()
        except errors.APIError as e:
            if "PerDay" in str(e):  # daily free-tier quota: waiting won't help, stop now
                raise SystemExit(f"Daily quota exhausted for this model:\n{e}")
            if e.code not in (429, 500, 503, 504) or attempt == config.MAX_RETRIES:
                raise
            wait = config.BASE_DELAY_SECONDS * 2 ** attempt
            print(f"  API error {e.code}, retrying in {wait}s ...")
            time.sleep(wait)


def cached_text(kind, key_parts, call):
    """Return the saved reply for key_parts, or make the API call once and save its text."""
    path = cache_path(kind, *key_parts)
    if path.exists():
        return json.loads(path.read_text())["text"]
    text = call_with_retry(call).text
    if text is None:
        raise RuntimeError("Model returned no text (blocked or empty response).")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": key_parts, "text": text}, ensure_ascii=False, indent=2))
    return text


def generate_text(prompt, schema=None, run=0):
    """Text reply from the Flash model. schema: optional JSON schema the reply is forced to follow.
    run: separate cache slot per run, so we can sample the same prompt several times."""
    cfg = None
    if schema:
        cfg = types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=schema)
    return cached_text("text", [config.TEXT_MODEL, prompt, schema, run],
                       lambda: client.models.generate_content(model=config.TEXT_MODEL, contents=prompt, config=cfg))


def transcribe(wav_bytes, instruction):
    """Speech -> text, used to check how understandable the TTS audio is."""
    audio_id = hashlib.sha256(wav_bytes).hexdigest()
    contents = [types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"), instruction]
    return cached_text("transcripts", [config.TRANSCRIBE_MODEL, audio_id, instruction],
                       lambda: tts_client.models.generate_content(model=config.TRANSCRIBE_MODEL, contents=contents))


def prebuilt(voice_name):
    return types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name))


def generate_audio(content, voices, model=None):
    """Text -> WAV bytes, cached as a .wav file.
    content: a plain prompt string, or a scene as a list of [speaker, text, style] turns; each turn becomes
             one text part whose speech_metadata carries the speaker and the style direction.
    voices:  one voice name (single speaker), or {speaker: voice} for two speakers (Gemini TTS allows at most 2).
    model:   defaults to config.TTS_MODEL."""
    model = model or config.TTS_MODEL
    path = cache_path("audio", model, content, voices, ext="wav")
    if path.exists():
        return path.read_bytes()
    if not isinstance(content, str):
        content = [types.Part(text=text, speech_metadata=types.SpeechMetadata(speaker=speaker, style=style))
                   for speaker, text, style in content]
    if isinstance(voices, str):
        speech = types.SpeechConfig(voice_config=prebuilt(voices))
    else:
        assert len(voices) <= 2, "Gemini TTS allows at most 2 speakers per request"
        speech = types.SpeechConfig(multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
            speaker_voice_configs=[types.SpeakerVoiceConfig(speaker=s, voice_config=prebuilt(v)) for s, v in voices.items()]))
    cfg = types.GenerateContentConfig(response_modalities=["AUDIO"], speech_config=speech)
    response = call_with_retry(
        lambda: tts_client.models.generate_content(model=model, contents=content, config=cfg))
    data = response.candidates[0].content.parts[0].inline_data.data
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data
