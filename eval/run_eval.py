"""Phase 3: plant known contradictions in copies of the episodes, run the checker, measure what it catches.
Usage: python eval/run_eval.py v1 [v2 ...]   (each version = prompts/continuity_judge_<version>.txt)"""
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so we can import the root modules
import config
from check_continuity import check_episode
from story import load_episode

EVAL_DIR = Path(__file__).parent
PLANTED = json.loads((EVAL_DIR / "planted_errors.json").read_text())
OUT = config.RESULTS_DIR / "eval_results.json"


def norm(s):
    """Drop the speaker tag, punctuation and extra spaces so quotes compare fairly."""
    s = re.sub(r"^[A-Z]+:\s*", "", s.strip())
    return " ".join(re.sub(r"[।,.!?'\"…]", " ", s).split())


def corrupt(n):
    """Episode n with all of its planted errors applied -> (text, {error_id: full edited line})."""
    text, errors = load_episode(n), [e for e in PLANTED if e["episode"] == n]
    for e in errors:
        assert text.count(e["original_text"]) == 1, f"{e['id']}: original text must appear exactly once"
        text = text.replace(e["original_text"], e["edited_text"])
    (EVAL_DIR / "corrupted").mkdir(exist_ok=True)
    (EVAL_DIR / "corrupted" / f"ep{n}.md").write_text(text)
    return text, {e["id"]: next(l for l in text.splitlines() if e["edited_text"] in l) for e in errors}


def matches(quote, line):
    """A flagged issue 'catches' a planted error if it quotes the edited line (fully, partly, or nearly)."""
    q, l = norm(quote), norm(line)
    return bool(q) and (q in l or l in q or difflib.SequenceMatcher(None, q, l).ratio() > 0.6)


def evaluate(version, run):
    caught, unmatched, clean_flags = set(), 0, 0
    for n in range(1, config.NUM_EPISODES + 1):
        clean_flags += len(check_episode(n, load_episode(n), version, run))  # every flag on a clean episode is false
        text, lines = corrupt(n)
        for issue in check_episode(n, text, version, run):
            hits = [eid for eid, line in lines.items() if matches(issue["line_quote"], line)]
            caught.update(hits)
            unmatched += not hits
    return {"run": run, "caught": sorted(caught), "missed": sorted({e["id"] for e in PLANTED} - caught),
            "catch_rate": len(caught) / len(PLANTED), "false_flags_on_clean": clean_flags,
            "unmatched_flags_on_corrupted": unmatched}


def summarize(runs):
    by_type = {}
    for e in PLANTED:
        t = by_type.setdefault(e["type"], {"planted": 0, "caught_avg": 0.0})
        t["planted"] += 1
        t["caught_avg"] += sum(e["id"] in r["caught"] for r in runs) / len(runs)
    rates = [r["catch_rate"] for r in runs]
    return {"catch_rate_min": min(rates), "catch_rate_avg": round(sum(rates) / len(rates), 3),
            "caught_in_any_run": len(set().union(*(r["caught"] for r in runs))),  # if we merged the 3 runs
            "false_flags_on_clean_avg": round(sum(r["false_flags_on_clean"] for r in runs) / len(runs), 2),
            "by_type": by_type,
            "times_caught_per_error": {e["id"]: sum(e["id"] in r["caught"] for r in runs) for e in PLANTED}}


results = json.loads(OUT.read_text()) if OUT.exists() else {}
for version in sys.argv[1:] or ["v1"]:
    runs = [evaluate(version, run) for run in range(config.EVAL_RUNS)]
    results[version] = {"model": config.TEXT_MODEL, "runs": runs, "summary": summarize(runs)}
OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))

total = len(PLANTED)
print(f"\n| prompt | caught per run (of {total}) | min catch rate | avg catch rate | caught in any run "
      "| false flags per run (3 clean episodes) | avg false flags |")
print("|---|---|---|---|---|---|---|")
for v, r in results.items():
    s = r["summary"]
    per_run = " / ".join(str(len(x["caught"])) for x in r["runs"])
    flags = " / ".join(str(x["false_flags_on_clean"]) for x in r["runs"])
    print(f"| {v} | {per_run} | {s['catch_rate_min']:.0%} | {s['catch_rate_avg']:.0%} | {s['caught_in_any_run']}/{total} "
          f"| {flags} | {s['false_flags_on_clean_avg']} |")
print("\n| error type | planted | " + " | ".join(f"{v} caught (avg of {config.EVAL_RUNS} runs)" for v in results) + " |")
print("|---|---|" + "---|" * len(results))
for t, info in next(iter(results.values()))["summary"]["by_type"].items():
    print(f"| {t} | {info['planted']} | " + " | ".join(f"{r['summary']['by_type'][t]['caught_avg']:.2f}" for r in results.values()) + " |")
for v, r in results.items():
    print(f"\n{v} misses per run: " + "; ".join(f"run {x['run']}: {', '.join(x['missed']) or 'none'}" for x in r["runs"]))
print(f"\nsaved {OUT.relative_to(config.ROOT)}")
