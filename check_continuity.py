"""Phase 2: LLM-as-judge. Flags lines in episode N that contradict the bible or the facts of episodes 1..N-1.
Usage: python check_continuity.py [prompt_version] [--drafts]
  prompt_version: v1 (default) or v2, reads prompts/continuity_judge_<version>.txt
  --drafts: check the raw LLM drafts in episodes/drafts/ instead of the final edited episodes"""
import json
import sys

import config
from llm import generate_text
from story import bible_text, load_episode, load_facts

SCHEMA = json.loads((config.PROMPTS_DIR / "checker_schema.json").read_text())


def check_episode(n, episode_text, version="v1", run=0):
    """Return the list of issues the judge finds in episode n (episode_text can be a corrupted copy)."""
    template = (config.PROMPTS_DIR / f"continuity_judge_{version}.txt").read_text()
    prompt = template.format(bible=bible_text(), previous_facts=load_facts(n - 1), n=n, episode=episode_text)
    return json.loads(generate_text(prompt, schema=SCHEMA, run=run))["issues"]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--drafts"]
    version, drafts = (args[0] if args else "v1"), "--drafts" in sys.argv
    report = {f"ep{n}": check_episode(n, load_episode(n, drafts), version) for n in range(1, config.NUM_EPISODES + 1)}
    out = config.RESULTS_DIR / f"continuity_{'drafts' if drafts else 'clean'}_{version}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    for ep, issues in report.items():
        print(f"{ep}: {len(issues)} issue(s)")
        for i in issues:
            print(f"  [{i['type']}, {i['severity']}] {i['line_quote'][:70]}\n      -> {i['explanation']}")
    print(f"saved {out.relative_to(config.ROOT)}")
