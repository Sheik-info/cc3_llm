"""Choose which cases the humans annotate, and split them between two annotators.
"""
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "epistemic" / "dataset" / "output" / "dataset.json"
OUT = ROOT / "epistemic" / "annotation" / "assignments.json"

SEED = 0
UNANIMOUS_SAMPLE = 100   # unanimous cases checked by a human
MIN_PER_STATUS = 15      # quota for rare statuses inside that sample
COMMON = 30              # cases annotated by both annotators


def agent_labels(folder):
    labels = defaultdict(list)   # case_id -> [(status, problem), ...] one per agent
    for agent in sorted(Path(folder).glob("annotator_*")):
        for f in agent.glob("*.json"):
            for l in json.loads(f.read_text(encoding="utf-8"))["labels"]:
                labels[l["case_id"]].append((l["status"], l.get("problem", "").strip()))
    return labels


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    rng = random.Random(SEED)
    core = [c for c in json.loads(DATASET.read_text(encoding="utf-8"))["cases"] if c["split"] == "core"]
    labels = agent_labels(sys.argv[1])
    missing = [c["id"] for c in core if len(labels.get(c["id"], [])) != 3]
    if missing:
        sys.exit(f"{len(missing)} cases do not have 3 agent labels, e.g. {missing[:3]}")

    # Strata: "hard" (disagreement or problem flagged) or the unanimous status
    strata = {}
    for c in core:
        statuses = {s for s, _ in labels[c["id"]]}
        
        flagged = bool(c["accessible_evidence_ids"]) and any(p for _, p in labels[c["id"]])
        strata[c["id"]] = "hard" if len(statuses) > 1 or flagged else statuses.pop()

    # All hard cases, plus a stratified sample of unanimous ones
    chosen = {i for i, s in strata.items() if s == "hard"}
    groups = defaultdict(list)
    for i, s in strata.items():
        if s != "hard":
            groups[s].append(i)
    total = sum(len(g) for g in groups.values())
    quota = {s: min(len(g), max(MIN_PER_STATUS, round(UNANIMOUS_SAMPLE * len(g) / total))) for s, g in groups.items()}
    while sum(quota.values()) > UNANIMOUS_SAMPLE:   # rare-status minimums are taken from the largest group
        big = max(quota, key=lambda s: quota[s] if quota[s] > MIN_PER_STATUS else -1)
        quota[big] -= 1
    for s, g in groups.items():
        chosen.update(rng.sample(sorted(g), quota[s]))

    common = set(rng.sample(sorted(chosen), COMMON))
    by_prop = defaultdict(list)
    for c in core:
        if c["id"] in chosen and c["id"] not in common:
            by_prop[c["proposition_id"]].append(c["id"])
    props = sorted(by_prop)
    rng.shuffle(props)
    split = {"A": set(), "B": set()}
    for p in sorted(props, key=lambda p: -len(by_prop[p])):
        smaller = min(split, key=lambda k: len(split[k]))
        split[smaller].update(by_prop[p])

    order = [c["id"] for c in core]   # keep the dataset order (checkpoints of a proposition in a row)
    result = {"seed": SEED, "common": [i for i in order if i in common],
              "A": [i for i in order if i in split["A"] or i in common],
              "B": [i for i in order if i in split["B"] or i in common]}
    OUT.write_text(json.dumps(result, indent=1), encoding="utf-8")
    Path(sys.argv[2]).write_text(json.dumps({"strata": strata, "quota": quota, "population": dict(Counter(strata.values()))}, indent=1), encoding="utf-8")
    print(f"chosen {len(chosen)} cases: {sum(1 for i in chosen if strata[i] == 'hard')} hard, unanimous sample {quota}")
    print(f"common {len(common)}, annotator A {len(result['A'])}, annotator B {len(result['B'])}")


if __name__ == "__main__":
    main()
