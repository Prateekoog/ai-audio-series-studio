"""Phase 4: turn Episode 1 into audio and stitch it into audio/ep1.wav with Python's built-in wave module.
Consecutive turns are grouped into scenes with at most 2 speakers (the Gemini TTS limit per request).
Each speaker gets their own voice, and each turn carries that speaker's style direction (config.VOICES).
A short pause is added between scenes."""
import difflib
import io
import json
import shutil
import subprocess
import wave

import config
from llm import generate_audio, transcribe
from story import load_bible, load_episode, parse_script, squash

EPISODE = 1
RATE, WIDTH, CHANNELS = 24000, 2, 1  # Gemini TTS output: 24 kHz, 16-bit, mono


def pcm_frames(audio):
    """WAV bytes -> raw PCM frames (TTS may also return headerless PCM, which is already frames)."""
    if audio[:4] != b"RIFF":
        return audio
    with wave.open(io.BytesIO(audio)) as w:
        assert (w.getframerate(), w.getsampwidth(), w.getnchannels()) == (RATE, WIDTH, CHANNELS), "unexpected format"
        return w.readframes(w.getnframes())


def scene_request(scene):
    """[(speaker, text), ...] -> (turns with style, voices) for one TTS call."""
    speakers = list(dict.fromkeys(s for s, _ in scene))  # unique, in order of appearance
    if len(speakers) == 1:
        voice, style = config.VOICES[speakers[0]]
        return [[None, " ".join(t for _, t in scene), style]], voice
    return [[s, t, config.VOICES[s][1]] for s, t in scene], {s: config.VOICES[s][0] for s in speakers}


# 1) Script -> turns: the title is announced first, consecutive lines by one speaker are merged
text = load_episode(EPISODE)
title = text.splitlines()[0].split(":", 1)[1].strip()
turns = [("NARRATOR", f"{load_bible()['series_title_hindi']}। एपिसोड {EPISODE}: {title}।")]
for speaker, line in parse_script(text):
    if turns[-1][0] == speaker:
        turns[-1] = (speaker, turns[-1][1] + " " + line)
    else:
        turns.append((speaker, line))

# 2) Turns -> scenes with at most 2 speakers each (fewer requests: the free tier allows 10 TTS calls a day)
scenes = [[turns[0]]]
for turn in turns[1:]:
    if len({s for s, _ in scenes[-1]} | {turn[0]}) <= 2:
        scenes[-1].append(turn)
    else:
        scenes.append([turn])

# 3) One TTS call per scene, stitched with silence in between
silence = b"\x00" * (int(RATE * config.PAUSE_SECONDS) * WIDTH)
out = config.AUDIO_DIR / f"ep{EPISODE}.wav"
with wave.open(str(out), "wb") as w:
    w.setnchannels(CHANNELS)
    w.setsampwidth(WIDTH)
    w.setframerate(RATE)
    for i, scene in enumerate(scenes, 1):
        content, voices = scene_request(scene)
        print(f"  scene {i}/{len(scenes)}: {len(scene)} turns, voices={voices}")
        w.writeframes(pcm_frames(generate_audio(content, voices)) + silence)
    seconds = w.getnframes() / RATE
print(f"saved {out.relative_to(config.ROOT)}: {len(turns)} turns in {len(scenes)} TTS requests, {seconds / 60:.1f} min")

# 4) QA: transcribe the finished episode and compare it with the script (catches skipped lines or
#    speaker names / style directions being read aloud)
heard = transcribe(out.read_bytes(), "Transcribe this Hindi audio drama word for word in Devanagari script. "
                                     "Output only the spoken words, no speaker names.")
expected = " ".join(t for _, t in turns)
check = {"tts_model": config.TTS_MODEL, "segments": len(scenes), "turns": len(turns), "minutes": round(seconds / 60, 2),
         "similarity_transcript_vs_script": round(difflib.SequenceMatcher(None, squash(heard), squash(expected)).ratio(), 3),
         "speaker_tags_heard": [s for s in config.VOICES if s in heard], "transcript": heard}
(config.RESULTS_DIR / f"ep{EPISODE}_audio_check_{config.TTS_MODEL}.json").write_text(json.dumps(check, ensure_ascii=False, indent=2))
print(f"QA: transcript vs script similarity = {check['similarity_transcript_vs_script']}, "
      f"speaker tags heard = {check['speaker_tags_heard'] or 'none'}")

if shutil.which("ffmpeg"):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out), str(out.with_suffix(".mp3"))], check=True)
    print(f"saved {out.with_suffix('.mp3').relative_to(config.ROOT)}")
else:
    print("ffmpeg not installed: skipping mp3 (brew install ffmpeg to enable)")
