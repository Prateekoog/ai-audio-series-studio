# AI Audio Series Studio

A small Python pipeline that **writes a serialized Hindi audio drama with an LLM, checks every episode for
continuity errors with an LLM-as-judge, measures that judge on planted errors, and voices Episode 1 with AI
text-to-speech.** Plain scripts, under 400 lines of Python. No frameworks, no database.

🎧 **Listen:** [`audio/ep1.wav`](audio/ep1.wav) · Episode 1 of *आधी रात की आवाज़ (The Midnight Voice)*, 2.8 min, 3 AI voices (narrator, Meera, the Caller)

---

## The problem

A long-running audio series has dozens of episodes, often several writers, and a lot of small facts: who is related
to whom, what year something happened, which leg a character limps on, what the supernatural rules are.
When one of those facts drifts, listeners notice, and checking it by hand doesn't scale.

This project asks two questions and answers them with measurements, not assumptions:
1. Can an LLM write episodes that stay consistent with a **story bible** and with earlier episodes?
2. How reliable is an **LLM continuity checker**? What does it catch, what does it miss, and how often does it raise false alarms?

## Pipeline

```mermaid
flowchart LR
    B["bible.json<br/>characters, places,<br/>world rules, timeline"] --> W["generate_episodes.py<br/>LLM writer"]
    W --> D["episodes/drafts/epN.md"]
    W --> F["episodes/epN_facts.json<br/>facts introduced"]
    F -. "facts from 1..N-1" .-> W
    D --> H["human edit<br/>episodes/EDITS.md"]
    H --> E["episodes/epN.md"]
    E --> C["check_continuity.py<br/>LLM judge + JSON schema"]
    B --> C
    F --> C
    C --> R1["results/continuity_*.json"]
    P["eval/planted_errors.json<br/>10 known contradictions"] --> V["eval/run_eval.py<br/>3 runs × prompt v1, v2"]
    E --> V
    V --> R2["results/eval_results.json"]
    E --> A["make_audio.py<br/>Gemini TTS, ≤2 speakers per request"]
    A --> O["audio/ep1.wav"]
```

1. **Story bible** ([`bible.json`](bible.json)): characters (age, role, relationships, personality, secret, current state),
   locations, 6 world rules, a dated timeline, and a 3-episode outline.
2. **Writer** ([`generate_episodes.py`](generate_episodes.py)): for episode N the model gets the bible plus the facts
   saved from episodes 1..N-1. It returns JSON `{title, script, facts}` (forced with a response schema). Every line is
   tagged `NARRATOR:` / `MEERA:` / … so the audio step can parse it. A format check rejects bad speaker tags,
   bracketed stage directions or scripts under 320 words and resamples (up to 3 tries).
3. **Human edit** ([`episodes/EDITS.md`](episodes/EDITS.md)): raw drafts are kept in `episodes/drafts/`. Five small fixes
   (three were real continuity errors) produce the final scripts.
4. **Continuity checker** ([`check_continuity.py`](check_continuity.py)): bible + earlier facts + episode N go to a judge
   prompt. A JSON schema forces a list of issues `{line_quote, contradicts, type, explanation, severity}`.
5. **Evaluation** ([`eval/run_eval.py`](eval/run_eval.py)): plants 10 known contradictions into copies of the episodes,
   runs the checker 3 times per prompt version, and matches flagged issues to planted errors.
6. **Audio** ([`make_audio.py`](make_audio.py)): consecutive turns are grouped into scenes with at most 2 speakers
   (the TTS limit per request), so Episode 1's 20 speaker turns need only 5 requests. Each speaker has a distinct
   prebuilt voice. Each turn is sent as its own text part, with the speaker's style direction (e.g. *"whispering slowly,
   gentle and eerie"*) in `speech_metadata`. The scenes are stitched with 0.6 s pauses into one WAV using Python's
   built-in `wave` module. Finally the episode is transcribed back and compared with the script as an automatic QA check.

Every API response (text, transcripts, audio segments) is **cached on disk** under a SHA-256 key of
(model, prompt, schema, run), so reruns are free. The whole evaluation (36 judge calls) replays from cache in under a second.
Rate-limit and server errors (429/500/503/504) are retried with exponential backoff (10 s, 20 s, 40 s), and a
*daily* quota error stops the run immediately instead of retrying.

## The story

*आधी रात की आवाज़ (The Midnight Voice)*, an original mystery thriller with a supernatural edge, set in the fictional
hill town of Kesarganj. **Meera Joshi** (29) hosts a live late-night radio show. At 2:10 AM the studio's old black
landline rings. A soft voice calls her *Didi*, the way her dead younger brother Kabir did, predicts that the town's
clock tower will stop at 7 AM, and then reveals the secret she has hidden since 2019. **Inspector Raghav Rawat** (31), her old
college friend, has a secret of his own. Each episode has at most two characters plus a narrator and ends on a cliffhanger.

| Ep | Title | Speakers | Cliffhanger |
|---|---|---|---|
| 1 | आधी रात की आवाज़ | Narrator, Meera, Caller | The Caller says she fell asleep at the wheel |
| 2 | सफेद कोहरा और पुरानी बातें | Narrator, Meera, Raghav | Raghav has known since 2019 there were no truck tyre marks |
| 3 | आखरी भविष्यवाणी | Narrator, Meera, Caller | "Didi, turn around", and the locked studio door creaks open |

## Results

All numbers below are copied from files in [`results/`](results/), produced by the scripts.

### 1. Planted-error evaluation ([`results/eval_results.json`](results/eval_results.json))

10 hand-written contradictions ([`eval/planted_errors.json`](eval/planted_errors.json)) cover 6 types across the
3 episodes. For each episode, one corrupted copy holds all of that episode's planted errors. A flagged issue counts as a
catch only if its `line_quote` matches the edited line (substring, or `difflib` similarity > 0.6). A **false flag** is
any issue raised on the 3 clean episodes. Judge model: `gemini-3.5-flash-lite`, 3 runs per prompt.

| prompt | caught per run (of 10) | min catch rate | avg catch rate | caught in any run | false flags per run (3 clean episodes) | avg false flags |
|---|---|---|---|---|---|---|
| v1 | 7 / 8 / 7 | 70% | 73% | 8/10 | 2 / 3 / 2 | 2.33 |
| v2 | 6 / 8 / 8 | 60% | 73% | 8/10 | 3 / 3 / 1 | 2.33 |

**By error type** (average number caught over 3 runs):

| error type | planted | v1 caught | v2 caught |
|---|---|---|---|
| timeline | 2 | 1.67 | 1.67 |
| world_rule | 2 | 2.00 | 2.00 |
| relationship | 1 | 0.00 | 0.67 |
| character_state | 2 | 1.00 | 1.00 |
| name | 2 | 2.00 | 2.00 |
| location | 1 | 0.67 | 0.00 |

### 2. Before vs after one prompt change

Prompts: [`continuity_judge_v1.txt`](prompts/continuity_judge_v1.txt) → [`continuity_judge_v2.txt`](prompts/continuity_judge_v2.txt).

**v1 misses, after reading the judge's raw outputs:**
- **E03** (Kabir called the *elder* brother): v1 *did* notice it in all 3 runs, but quoted the wrong line (or glued two
  lines together), so it couldn't be matched to the planted error.
- **E05** (Raghav limps on the *right* leg instead of the left): never noticed.
- **False flags** were mostly the story's deliberate mysteries (a locked door opening) or over-literal readings of world rules.

**The v2 change** (one revision of the prompt): a line-by-line procedure that pulls out every concrete detail
(names, family terms, numbers, times, body side, phones…) and compares it with the bible. It also tells the judge to
quote exactly one line, and not to report missing details, deliberate mysteries, or things it concludes are fine.

**What happened:**
- The quote fix worked: **relationship catches went from 0.00 to 0.67** (E03 caught in 2 of 3 runs).
- The location error (E08, a "new bridge" when the bible says there's only one bridge) dropped from 0.67 to 0.00. It
  needs an inference ("only one bridge, so 'new bridge' is wrong"), and the per-detail procedure seems to skip that.
- Average catch rate was unchanged (73% → 73%), the worst run got worse (70% → 60%), and average false flags were
  unchanged (2.33 → 2.33).
- **Takeaway:** with a small judge model, prompt changes moved errors between types instead of reducing them. With
  10 errors × 3 runs the difference is within noise. Merging the 3 runs catches 8/10 for both prompts, so an ensemble
  vote looks more promising than more prompt wording.

### 3. Real errors in the AI drafts ([`episodes/EDITS.md`](episodes/EDITS.md))

The writer model made its own mistakes: a wrong town name (रेडियो **केशवगंज** instead of केसरगंज), a broken world
rule (only Harish has a studio key, but Meera has one too), and the Caller calling her "Meera" instead of "Didi".
The checker was run on the raw drafts with both prompts
([`continuity_drafts_v1.json`](results/continuity_drafts_v1.json), [`continuity_drafts_v2.json`](results/continuity_drafts_v2.json))
and **caught none of the three**. These were fixed by hand before the evaluation, so the "clean" episodes really are clean.

### 4. Devanagari vs Roman script for TTS ([`results/tts_format_test_gemini-3.8-flash-tts.json`](results/tts_format_test_gemini-3.8-flash-tts.json))

The same Hindi line was synthesized in both scripts with `gemini-3.8-flash-tts` and transcribed back with
`gemini-3.5-transcribe`. Both scored **0.845** similarity to the original, with identical transcripts (the only difference
from the original is the spoken time written as "2:10"). It was a tie, so the series uses **Devanagari**: it's the native
script, it has no spelling ambiguity, and the judge quotes lines more reliably in it. Samples are in `audio/format_test_*.wav`.

**A failure mode found along the way** ([`results/tts_format_test_gemini-3.8-flash-lite-tts.json`](results/tts_format_test_gemini-3.8-flash-lite-tts.json)):
the same test on `gemini-3.8-flash-lite-tts`, with the style instruction and the line mixed in one text prompt, scored
**0.195 / 0.150**. The model *improvised a different sentence* instead of reading the line. That's why `make_audio.py`
sends each line as its own verbatim text part and puts the style direction in `speech_metadata` (next section).

### 5. Episode 1 audio QA ([`results/ep1_audio_check_gemini-3.8-flash-tts.json`](results/ep1_audio_check_gemini-3.8-flash-tts.json))

`make_audio.py` transcribes the finished `ep1.wav` and compares it with the script. Results with `gemini-3.8-flash-tts`:
**2.75 min** of audio from **5 TTS requests** (20 speaker turns), **0.955** transcript-vs-script similarity, and no
speaker tags read aloud. The earlier Lite TTS render
([`results/ep1_audio_check_gemini-3.8-flash-lite-tts.json`](results/ep1_audio_check_gemini-3.8-flash-lite-tts.json))
scored 0.964, so the full model is slightly less word-exact on this check, which measures intelligibility, not acting.

## How to run

```bash
git clone https://github.com/Prateekoog/ai-audio-series-studio.git && cd ai-audio-series-studio
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # paste your Gemini API key into .env
```

```bash
python check_setup.py             # list available models + one test call
python tts_format_test.py         # Devanagari vs Roman TTS test
python generate_episodes.py       # write drafts + facts (episodes/drafts/, episodes/*_facts.json)
python check_continuity.py v1     # judge the clean episodes  (add --drafts for the raw drafts)
python eval/run_eval.py v1 v2     # planted-error evaluation, prints the tables above
python make_audio.py              # audio/ep1.wav (and .mp3 if ffmpeg is installed)
```

The text cache (`cache/text`, `cache/transcripts`) is committed, so every text step above replays **without any API
calls**. Only `make_audio.py` calls the API again, because the audio-segment cache isn't committed to keep the repo small.

**Models** (picked from the live model list in `check_setup.py`, set in [`config.py`](config.py)):
- Text (writer and judge): `gemini-3.5-flash-lite`. The newest Flash model (`gemini-3.8-flash`) allows only 20 requests
  a day on the free tier; this project needs about 50, and failed requests count too.
- TTS: plain `generateContent` on the `v1beta` endpoint (the stable `v1` endpoint doesn't serve any TTS model).
  The script-format test and the episode audio both use `gemini-3.8-flash-tts` (free tier: 10 requests a day).
  An earlier render with `gemini-3.8-flash-lite-tts` is kept as a QA comparison.
- Transcription checks: `gemini-3.5-transcribe`.

## Limitations

- **Small eval.** 10 planted errors × 3 runs: one error is 10 percentage points, so v1 vs v2 differences are within noise.
- **Overfitting risk.** v2 was written after reading v1's misses on the *same* 10 errors. There's no held-out set.
- **What the judge misses:** small physical details (left vs right leg), errors that need an inference (a "new bridge"
  when there's only one), misspelled proper nouns in natural text (केशवगंज), and sometimes it quotes the wrong line.
- **False alarms:** about 2.3 per 3 clean episodes, mostly deliberate mysteries or over-literal readings of world rules.
- **Strict matching:** if the judge finds an error but quotes a different line, it counts as a miss (E03 in v1).
- **Facts are self-reported** by the writer model and can be incomplete. The judge sees those facts, not the full text of earlier episodes.
- **Free-tier limits** decided the model choice (Flash-Lite as writer and judge). A stronger judge would likely do better.
- **Audio:** Pauses between scenes are fixed, and there's no music or sound
  effects. The Lite TTS model improvises when instructions are mixed into the text (section 4). The audio QA score
  measures intelligibility, not acting quality, so a human should still listen. The TTS endpoint is `v1beta`.

## Next steps

- Grow the planted-error set to 50+ errors and keep a held-out split, so prompt changes can be judged fairly.
- Majority vote or union across runs (merging 3 runs already reached 8/10), or a stronger judge model.
- A two-pass judge: first pull every factual claim out of the episode, then check each claim against the bible.
- Give the judge the full text of earlier episodes, not only the extracted facts.
- Sound design: ambience and effects.

## Project structure

```
config.py              all settings: models, voices, folders, retry
llm.py                 Gemini clients + disk cache + retry/backoff (generate_text, generate_audio, transcribe)
story.py               read bible, episodes, facts; parse "SPEAKER: line" scripts
check_setup.py         list models + test call
tts_format_test.py     Devanagari vs Roman TTS test
generate_episodes.py   LLM writer (episodes/drafts/, episodes/*_facts.json)
check_continuity.py    LLM judge
make_audio.py          Episode 1 -> audio/ep1.wav
bible.json             story bible
prompts/               every prompt and JSON schema as plain files
episodes/              final scripts, drafts, facts, EDITS.md
eval/                  planted_errors.json, run_eval.py, corrupted/ (generated)
results/               every number in this README comes from here
cache/                 cached API responses
```
