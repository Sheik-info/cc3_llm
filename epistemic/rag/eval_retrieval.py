"""Retrieval quality on the test quests: how many hand-picked evidence passages the retriever finds.

For each core case of the test quests, the proposition is the query and the pool is the quest up to the
checkpoint. An evidence passage counts as found when a retrieved chunk of the same step shares a line with it.
Reports the recall of all evidence and of the latest evidence (the one most likely to change the status), and
checks that no retrieved chunk lies beyond the checkpoint.

Usage: python epistemic/rag/eval_retrieval.py [--n 6] [--quests dev|test]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from retrieval import ROOT, Retriever  # noqa: E402

DATASET = ROOT / "epistemic" / "dataset" / "output" / "dataset.json"
SPLIT = ROOT / "epistemic" / "benchmark" / "split.json"


def found(ev, chunks):
    return any(c["step"] == ev["step"] and c["lines"][0] <= ev["lines"][1] and ev["lines"][0] <= c["lines"][1] for c in chunks)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--n", type=int, default=6)
    p.add_argument("--quests", choices=["dev", "test"], default="test")
    a = p.parse_args()
    d = json.loads(DATASET.read_text(encoding="utf-8"))
    test = set(json.loads(SPLIT.read_text(encoding="utf-8"))[a.quests])
    evidence = {e["id"]: e for e in d["evidence"]}
    r = Retriever()
    n_ev = hit_ev = n_last = hit_last = leaks = n_cases = 0
    for c in d["cases"]:
        if c["split"] != "core" or c["quest"] not in test:
            continue
        chunks = r.search(c["proposition"], c["proposition_id"].split(".")[0], c["checkpoint"], a.n)
        leaks += sum(ch["step"] > c["checkpoint"] for ch in chunks)
        evs = [evidence[i] for i in c["accessible_evidence_ids"]]
        n_cases += 1
        n_ev += len(evs)
        hit_ev += sum(found(e, chunks) for e in evs)
        if evs:
            n_last += 1
            hit_last += found(max(evs, key=lambda e: (e["step"], e["lines"][0])), chunks)
    print(f"{n_cases} {a.quests} cases, top {a.n} chunks: evidence recall {hit_ev / n_ev:.2f} ({hit_ev}/{n_ev}), "
          f"latest-evidence recall {hit_last / n_last:.2f} ({hit_last}/{n_last}), chunks beyond the checkpoint: {leaks}")


if __name__ == "__main__":
    main()
