"""Phase 1 check: the same Hindi line in Devanagari vs Roman script -> TTS -> transcribe back.
The script whose audio transcribes closer to the original line is the easier one to understand.
Usage: python tts_format_test.py [tts_model]   (default gemini-3.8-flash-tts, the model the decision was made with)"""
import difflib
import json
import sys

import config
from llm import generate_audio, transcribe
from story import squash

MODEL = sys.argv[1] if len(sys.argv) > 1 else "gemini-3.8-flash-tts"
DEVANAGARI = "आधी रात के ठीक दो बजकर दस मिनट पर, स्टूडियो का पुराना काला फ़ोन बज उठा।"
ROMAN = "Aadhi raat ke theek do bajkar das minute par, studio ka purana kaala phone baj utha."
ASK = "Transcribe this Hindi speech word for word in Devanagari script. Output only the transcript."

voice, style = config.VOICES["NARRATOR"]
template = (config.PROMPTS_DIR / "tts_line.txt").read_text()  # style instruction + line in one text prompt
results = {"tts_model": MODEL}
for name, line in [("devanagari", DEVANAGARI), ("roman", ROMAN)]:
    wav = generate_audio(template.format(style=style, line=line), voice, model=MODEL)
    (config.AUDIO_DIR / f"format_test_{MODEL}_{name}.wav").write_bytes(wav)
    heard = transcribe(wav, ASK).strip()
    score = difflib.SequenceMatcher(None, squash(heard), squash(DEVANAGARI)).ratio()
    results[name] = {"input_line": line, "transcript": heard, "similarity_to_original": round(score, 3)}
    print(f"{name:11} similarity={score:.3f}  heard: {heard}")

(config.RESULTS_DIR / f"tts_format_test_{MODEL}.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
