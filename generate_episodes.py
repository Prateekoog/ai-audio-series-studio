"""Phase 1: write episodes 1..3. Each episode gets the bible + the facts saved from earlier episodes.
Raw scripts go to episodes/drafts/; the final scripts in episodes/ are the drafts after a light human edit
(listed in episodes/EDITS.md), so rerunning this never overwrites the edited versions."""
import json

import config
from llm import generate_text
from story import bible_text, load_bible, load_facts, parse_script

template = (config.PROMPTS_DIR / "episode_writer.txt").read_text()
schema = json.loads((config.PROMPTS_DIR / "episode_schema.json").read_text())
MAX_TRIES = 3    # resample if the format check fails (each try is a separate cached run)
MIN_WORDS = 320  # target is 350-450; Flash-Lite tends to write short

for n in range(1, config.NUM_EPISODES + 1):
    outline = load_bible()["season_outline"][n - 1]
    allowed = {"NARRATOR", *outline["speakers"]}
    prompt = template.format(
        n=n, total=config.NUM_EPISODES, bible=bible_text(), previous_facts=load_facts(n - 1),
        beats=outline["beats"], speakers=", ".join(outline["speakers"]), first_speaker=outline["speakers"][0])

    for run in range(MAX_TRIES):
        episode = json.loads(generate_text(prompt, schema=schema, run=run))
        lines = parse_script(episode["script"])
        words = sum(len(text.split()) for _, text in lines)
        problems = []
        if bad := {s for s, _ in lines} - allowed:  # the audio step needs every tag to be a known speaker
            problems.append(f"bad speaker tags {bad}")
        if "(" in episode["script"]:
            problems.append("stage directions in brackets")
        if words < MIN_WORDS:
            problems.append("too short")
        print(f"ep{n} try {run + 1}: {episode['title']} | {len(lines)} lines, {words} words, "
              f"{len(episode['facts'])} facts" + (f" | REJECTED: {', '.join(problems)}" if problems else ""))
        if not problems:
            break
    else:
        raise SystemExit(f"ep{n}: format still wrong after {MAX_TRIES} tries")

    (config.EPISODES_DIR / "drafts").mkdir(exist_ok=True)
    (config.EPISODES_DIR / "drafts" / f"ep{n}.md").write_text(f"# Episode {n}: {episode['title']}\n\n{episode['script'].strip()}\n")
    (config.EPISODES_DIR / f"ep{n}_facts.json").write_text(json.dumps(episode["facts"], ensure_ascii=False, indent=2))
