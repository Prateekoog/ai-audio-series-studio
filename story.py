"""Small helpers to read the story files: bible, episodes and the facts saved after each episode."""
import json
import re

import config

LINE = re.compile(r"^([A-Z]+):\s*(.+)$")  # "MEERA: ..." -> ("MEERA", "...")


def load_bible():
    return json.loads((config.ROOT / "bible.json").read_text())


def bible_text():
    """The bible as JSON text for prompts, without the season outline (a writing plan, not canon)."""
    canon = {k: v for k, v in load_bible().items() if k != "season_outline"}
    return json.dumps(canon, ensure_ascii=False, indent=2)


def load_episode(n, drafts=False):
    """Final (human-edited) script, or the raw LLM draft from episodes/drafts/."""
    folder = config.EPISODES_DIR / "drafts" if drafts else config.EPISODES_DIR
    return (folder / f"ep{n}.md").read_text()


def load_facts(upto):
    """Facts from episodes 1..upto as a bullet list (what later episodes must stay consistent with)."""
    lines = []
    for n in range(1, upto + 1):
        for f in json.loads((config.EPISODES_DIR / f"ep{n}_facts.json").read_text()):
            lines.append(f"- (episode {n}, {f['type']}) {f['fact']}")
    return "\n".join(lines) or "(none: this is the first episode)"


def squash(s):
    """Remove spaces, punctuation and nukta dots so two Hindi texts can be compared letter by letter."""
    return re.sub(r"[\s।,.!?'\"\-…:़]+", "", s)


def parse_script(text):
    """Episode text -> [(speaker, line)]. The title and blank lines are skipped."""
    return [m.groups() for m in map(LINE.match, text.splitlines()) if m]
