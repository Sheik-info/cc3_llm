"""Build the reference labels of every case and report agreement.

Reads every epistemic/dataset/output/annotations_*.csv exported from the annotation page,
epistemic/annotation/adjudications.csv (the status the annotators agreed on, after discussion, for each case
they had labelled differently), and the 3 agent pre-annotations.
Writes epistemic/dataset/output/labels.csv, one row per core caseç
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "epistemic" / "dataset" / "output" / "dataset.json"
OUT_DIR = ROOT / "epistemic" / "dataset" / "output"
ADJUDICATIONS = ROOT / "epistemic" / "annotation" / "adjudications.csv"
ANSWER = {"CONFIRMED": "yes", "REFUTED": "no"}


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[s] * cb[s] for s in ca) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    # Human labels: name -> {case_id: status}, empty statuses (not annotated) skipped
    humans = defaultdict(dict)
    for f in sorted(OUT_DIR.glob("annotations_*.csv")):
        for r in csv.DictReader(f.open(encoding="utf-8-sig")):
            if r["status"]:
                humans[r["annotator"]][r["case_id"]] = r["status"]
    adjudicated = {r["case_id"]: r for r in csv.DictReader(ADJUDICATIONS.open(encoding="utf-8"))}

    # Gold: the single human label, or the adjudicated one when humans disagree
    gold, problems = {}, []
    for case_id in sorted({i for h in humans.values() for i in h}):
        labels = {n: h[case_id] for n, h in humans.items() if case_id in h}
        if len(set(labels.values())) == 1:
            gold[case_id] = (next(iter(labels.values())), "+".join(labels), "")
        elif case_id in adjudicated:
            gold[case_id] = (adjudicated[case_id]["status"], "+".join(labels) + " (adjudicated)", adjudicated[case_id]["reason"])
        else:
            problems.append(f"{case_id}: {labels}")
    if problems:
        sys.exit("disagreements without adjudication:\n" + "\n".join(problems))

    agents = defaultdict(list)
    for f in Path(sys.argv[1]).glob("annotator_*/*.json"):
        for l in json.loads(f.read_text(encoding="utf-8"))["labels"]:
            agents[l["case_id"]].append(l["status"])
    strata = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["strata"]

    # One row per core case: human label if any, else the agents' majority
    core = [c["id"] for c in json.loads(DATASET.read_text(encoding="utf-8"))["cases"] if c["split"] == "core"]
    rows, dropped = [], []
    for case_id in core:
        if case_id in gold:
            status, who, reason = gold[case_id]
            rows.append([case_id, status, "human", who, reason])
        else:
            status, votes = Counter(agents[case_id]).most_common(1)[0]
            if votes >= 2:
                rows.append([case_id, status, "agents", f"{votes}/3 agents", ""])
            else:
                dropped.append(case_id)
    with (OUT_DIR / "labels.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "status", "answer", "source", "annotators", "adjudication_reason"])
        for case_id, status, source, who, reason in rows:
            w.writerow([case_id, status, ANSWER.get(status, "unknown"), source, who, reason])
    print(f"{len(rows)} cases written to {(OUT_DIR / 'labels.csv').relative_to(ROOT)}: "
          f"{len(gold)} human, {len(rows) - len(gold)} agents, {len(dropped)} left out (no agent majority)")
    print("  human statuses:", dict(Counter(s for s, _, _ in gold.values())))

    # Agreement between humans, before discussion
    names = sorted(humans)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = sorted(set(humans[a]) & set(humans[b]))
            if both:
                same = sum(humans[a][c] == humans[b][c] for c in both)
                k = kappa([humans[a][c] for c in both], [humans[b][c] for c in both])
                print(f"humans {a}/{b}: {same}/{len(both)} identical, kappa {k:.2f}")

    # Agreement between the human labels and the agents
    unanimous = [c for c in gold if strata[c] != "hard"]
    ok = sum(gold[c][0] == strata[c] for c in unanimous)
    p = ok / len(unanimous)
    print(f"gold vs agents, cases where the 3 agents agree: {ok}/{len(unanimous)} = {p:.1%} "
          f"(95% CI +/- {1.96 * math.sqrt(p * (1 - p) / len(unanimous)):.1%})")
    for s in sorted({strata[c] for c in unanimous}):
        ids = [c for c in unanimous if strata[c] == s]
        print(f"  {s}: {sum(gold[c][0] == s for c in ids)}/{len(ids)}")
    hard = [c for c in gold if strata[c] == "hard"]
    major = sum(gold[c][0] == Counter(agents[c]).most_common(1)[0][0] for c in hard)
    print(f"gold vs agent majority, hard cases: {major}/{len(hard)}")


if __name__ == "__main__":
    main()
