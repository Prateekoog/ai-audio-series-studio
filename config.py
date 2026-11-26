"""Every setting lives here. Other scripts import from this file, nothing is hardcoded elsewhere."""
import os
from pathlib import Path

ROOT = Path(__file__).parent

# Models: chosen from the list that check_setup.py prints (never typed from memory).
# Newest Flash in the v1 list is gemini-3.8-flash, but its free tier allows only 20 requests/day
# (hit in Phase 0) and this project needs ~50. So we use Flash-Lite, which has its own quota.
# Override for one run without editing code: TEXT_MODEL=gemini-3.8-flash python check_setup.py
TEXT_MODEL = os.getenv("TEXT_MODEL", "gemini-3.5-flash-lite")
# TTS: gemini-3.8-flash-tts allows only 10 requests/day on the free tier (hit in Phase 4; the format test in
# results/tts_format_test.json was made with it). Episode audio uses the Flash-Lite TTS model, which has its own quota.
TTS_MODEL = "gemini-3.8-flash-lite-tts"
TRANSCRIBE_MODEL = "gemini-3.5-transcribe"    # speech-to-text, only used to check TTS output
API_VERSION = "v1"          # stable endpoint, used for text
TTS_API_VERSION = "v1beta"  # TTS/transcribe models are only served here; still plain generateContent

# Folders
PROMPTS_DIR = ROOT / "prompts"
EPISODES_DIR = ROOT / "episodes"
RESULTS_DIR = ROOT / "results"
AUDIO_DIR = ROOT / "audio"
CACHE_DIR = ROOT / "cache"

# Story / evaluation
NUM_EPISODES = 3
EVAL_RUNS = 3  # LLM output varies, so the checker is run 3 times

# Audio: speaker tag -> (prebuilt Gemini voice, style direction sent with every line)
VOICES = {
    "NARRATOR": ("Charon", "a calm, deep storyteller, slow and suspenseful"),
    "MEERA": ("Kore", "a late-night radio host, warm on the surface but tense underneath"),
    "RAGHAV": ("Orus", "a tired police inspector, low and firm"),
    "CALLER": ("Enceladus", "a mysterious young man, whispering slowly, gentle and eerie"),
}
PAUSE_SECONDS = 0.6  # silence between speaker turns

# Retry on rate-limit / overload errors: waits 10s, 20s, 40s.
# Kept low on purpose: failed requests also count against the free daily quota (seen in Phase 0).
MAX_RETRIES = 3
BASE_DELAY_SECONDS = 10
TIMEOUT_SECONDS = 180  # max wait for one API call (a full episode can take a while)
