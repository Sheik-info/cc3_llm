"""Fix a dev/test split by quest.

Dev quests are drawn at random (seed 0) among the quests with no human label, so that the human gold stays
entirely in the test set. Errors are analysed and new methods designed on dev only, test is scored once.

"""
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "epistemic" / "dataset" / "output"
N_DEV_QUESTS = 6

dataset = json.loads((OUT / "dataset.json").read_text(encoding="utf-8"))
labels = {r["case_id"]: r for r in csv.DictReader((OUT / "labels.csv").open(encoding="utf-8"))}
quests = sorted({c["quest"] for c in dataset["cases"]})
human = {c["quest"] for c in dataset["cases"] if labels.get(c["id"], {}).get("source") == "human"}
dev = sorted(random.Random(0).sample([q for q in quests if q not in human], N_DEV_QUESTS))
split = {"seed": 0, "dev": dev, "test": [q for q in quests if q not in dev]}
(Path(__file__).parent / "split.json").write_text(json.dumps(split, indent=1, ensure_ascii=False), encoding="utf-8")
n = sum(1 for c in dataset["cases"] if c["quest"] in dev and c["id"] in labels)
print(f"dev: {len(dev)} quests, {n} labelled core cases; test: {len(split['test'])} quests, {len(labels) - n} cases")
print("\n".join(dev))
