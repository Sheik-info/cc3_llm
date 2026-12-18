"""Step 1 of the dataset: rank the quests that look like an investigation.

A good quest for the dataset contains doubt early (a rumour, a suspicion, a ghost story...)
and a revelation later (the truth, a lie exposed, a confession...). For each quest with at
least MIN_STEPS dialogue steps, the score is:

    (doubt cues in the first half of the steps) + (revelation cues in the second half)

This is only a keyword heuristic to decide which quests to read first: the candidates are
then read in full before any proposition is written.
"""
import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "documents.jsonl"
OUTPUT = Path(__file__).resolve().parent / "output" / "shortlist.csv"
MIN_STEPS = 3

DOUBT = re.compile(
    r"\b(rumou?rs?|heard that|they say|supposedly|suspicious|suspect\w*|might have|maybe|perhaps"
    r"|could it be|don't tell me|ghost|curse\w*)\b", re.I)
REVEAL = re.compile(
    r"\b(truth|lie[sd]?|lying|turns out|actually|in fact|made it all up|misunderstand\w*|the real"
    r"|so that's|it was you|culprit|confess\w*)\b", re.I)

COLUMNS = ["title", "version", "area", "dialogue_steps", "chars", "doubt_hits", "reveal_hits", "score", "url"]


def dialogue_steps(doc):
    """The quest's dialogue sections, in game order ("Steps" summary excluded: it spoils)."""
    return [s["text"] for s in doc["sections"] if s["heading"].startswith("Dialogue")]


def score_quest(doc):
    steps = dialogue_steps(doc)
    half = max(1, len(steps) // 2)
    early, late, full = "\n".join(steps[:half]), "\n".join(steps[half:]), "\n".join(steps)
    return {
        "title": doc["title"], "version": doc["version"], "area": doc.get("area") or "",
        "dialogue_steps": len(steps), "chars": len(full),
        "doubt_hits": len(DOUBT.findall(full)), "reveal_hits": len(REVEAL.findall(full)),
        "score": len(DOUBT.findall(early)) + len(REVEAL.findall(late)), "url": doc["url"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--top", type=int, default=25, help="how many quests to print")
    args = parser.parse_args()

    docs = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines()]
    quests = [d for d in docs if d["kind"] == "quest" and len(dialogue_steps(d)) >= MIN_STEPS]
    rows = sorted((score_quest(d) for d in quests), key=lambda r: -r["score"])

    OUTPUT.parent.mkdir(exist_ok=True)
    with open(OUTPUT, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(rows)} quests ranked -> {OUTPUT.relative_to(ROOT)}")
    for r in rows[: args.top]:
        print(f"{r['score']:4d}  {r['dialogue_steps']:3d} steps  v{r['version']:5}  {r['title']}")


if __name__ == "__main__":
    main()
