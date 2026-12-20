"""Combine the direct and decompose runs of a model (method "combined").

The two methods err in opposite directions: direct is too cautious, decompose too committed. Rule, defined from
the errors of decompose on the dev quests and fixed before scoring the test quests: keep the status when the two
agree, else keep the less committed of the two (UNKNOWN < TENTATIVE < DISPUTED < CONFIRMED = REFUTED), and
TENTATIVE when one says CONFIRMED and the other REFUTED. No model is called: both inputs are existing runs.
"""
import argparse
import json
from pathlib import Path

RUNS = Path(__file__).parent / "runs"
RANK = {"UNKNOWN": 0, "TENTATIVE": 1, "DISPUTED": 2, "CONFIRMED": 3, "REFUTED": 3}


def least_committed(votes):
    votes = [v for v in votes if v in RANK]
    if not votes:
        return None
    low = min(RANK[v] for v in votes)
    kept = {v for v in votes if RANK[v] == low}
    return kept.pop() if len(kept) == 1 else "TENTATIVE"   # CONFIRMED against REFUTED


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True)
    p.add_argument("--suffix", default="", help="run name suffix of both inputs, e.g. _rag")
    a = p.parse_args()
    name = a.model.replace("/", "_")
    sfx = a.suffix
    direct, decompose = ({r["case_id"]: r["status"] for r in map(json.loads, (RUNS / f"{name}__{m}{sfx}.jsonl").open(encoding="utf-8"))}
                         for m in ("direct", "decompose"))
    with (RUNS / f"{name}__combined{sfx}.jsonl").open("w", encoding="utf-8") as f:
        for cid in direct:
            votes = [direct[cid], decompose.get(cid)]
            f.write(json.dumps({"case_id": cid, "model": a.model, "method": "combined" + sfx,
                                "votes": votes, "status": least_committed(votes)}) + "\n")


if __name__ == "__main__":
    main()
