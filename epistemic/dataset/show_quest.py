"""Print a quest's dialogue with an address `step.line` in front of every line.

A step is one quest objective as shown in the game's quest log (wiki section
"Dialogue > <objective>"), in game order. The "Steps" summary of the wiki is not shown:
it tells the whole quest and would spoil. Evidence in the dataset is located with these
addresses (e.g. step 4, lines 3 to 12), so this script is the reference for line numbers.

Usage, from the repository root:
    python epistemic/dataset/show_quest.py "Who Took My Blings?"        # whole quest
    python epistemic/dataset/show_quest.py "Who Took My Blings?" 4 6    # steps 4 to 6 only
Read-only: nothing is written.
"""
import argparse
import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "documents.jsonl"


def load_quests():
    docs = (json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines())
    return {d["title"]: d for d in docs if d["kind"] == "quest"}


def dialogue_steps(doc):
    """(heading, lines) of each dialogue step, in game order."""
    return [(s["heading"], s["text"].splitlines()) for s in doc["sections"] if s["heading"].startswith("Dialogue")]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("title", help="exact quest title")
    parser.add_argument("first_step", nargs="?", type=int, help="first step to show (default: 0)")
    parser.add_argument("last_step", nargs="?", type=int, help="last step to show (default: last)")
    args = parser.parse_args()

    quests = load_quests()
    if args.title not in quests:
        close = difflib.get_close_matches(args.title, quests, n=5, cutoff=0.4)
        sys.exit(f"Unknown quest title: {args.title!r}" + (f"\nDid you mean: {close}" if close else ""))

    doc = quests[args.title]
    steps = dialogue_steps(doc)
    first = args.first_step if args.first_step is not None else 0
    last = args.last_step if args.last_step is not None else len(steps) - 1
    if not 0 <= first <= last < len(steps):
        sys.exit(f"Steps must be within 0..{len(steps) - 1}")

    print(f"# {doc['title']} | version {doc['version']} | {len(steps)} dialogue steps (0..{len(steps) - 1})")
    for i in range(first, last + 1):
        heading, lines = steps[i]
        optional = "  [optional]" if "(Optional)" in heading else ""
        print(f"\n=== STEP {i}: {heading}{optional}")
        for j, line in enumerate(lines):
            print(f"{i}.{j}\t{line}")


if __name__ == "__main__":
    main()
