"""Score every run of epistemic/benchmark/runs/ against epistemic/dataset/output/labels.csv.

Confidence intervals: bootstrap over propositions

"""
import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABELS = ROOT / "epistemic" / "dataset" / "output" / "labels.csv"
DATASET = ROOT / "epistemic" / "dataset" / "output" / "dataset.json"
RUNS = ROOT / "epistemic" / "benchmark" / "runs"
OUT = ROOT / "epistemic" / "benchmark" / "scores.json"
STATUSES = ["UNKNOWN", "TENTATIVE", "DISPUTED", "CONFIRMED", "REFUTED"]
FLIP = {"CONFIRMED": "REFUTED", "REFUTED": "CONFIRMED"}
SETTLED = {"CONFIRMED", "REFUTED"}
BOOT = 2000


def macro_f1(pairs):
    f1s = []
    for s in STATUSES:
        tp = sum(p == s and g == s for p, g in pairs)
        fp = sum(p == s and g != s for p, g in pairs)
        fn = sum(p != s and g == s for p, g in pairs)
        if tp + fp + fn:
            f1s.append(2 * tp / (2 * tp + fp + fn))
    return sum(f1s) / len(f1s) if f1s else 0.0


def metrics(ids, pred, gold, neg_pred, update_ids):
    pairs = [(pred.get(i), gold[i]) for i in ids]
    n = len(pairs)
    uncertain = [(p, g) for p, g in pairs if g not in SETTLED]
    settled = [(p, g) for p, g in pairs if g in SETTLED]
    upd = [i for i in ids if i in update_ids]
    neg = [i for i in ids if pred.get(i) and neg_pred.get(i)]
    return {
        "n": n,
        "accuracy": sum(p == g for p, g in pairs) / n,
        "macro_f1": macro_f1(pairs),
        "premature": sum(p in SETTLED for p, _ in uncertain) / max(1, len(uncertain)),
        "over_cautious": sum(p is not None and p not in SETTLED for p, _ in settled) / max(1, len(settled)),
        "wrong_polarity": sum(p == FLIP[g] for p, g in settled) / max(1, len(settled)),
        "disputed_tentative": sum({p, g} == {"DISPUTED", "TENTATIVE"} for p, g in pairs) / n,
        "invalid": sum(p is None for p, _ in pairs) / n,
        "update_accuracy": sum(pred.get(i) == gold[i] for i in upd) / len(upd) if upd else None,
        "negation_consistency": sum(neg_pred[i] == FLIP.get(pred[i], pred[i]) for i in neg) / len(neg) if neg else None,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--compare", nargs="*", default=[], help="pairs of run names, e.g. A B C D compares A-B and C-D")
    a = ap.parse_args()

    labels = {r["case_id"]: r for r in csv.DictReader(LABELS.open(encoding="utf-8"))}
    cases = [c for c in json.loads(DATASET.read_text(encoding="utf-8"))["cases"] if c["split"] == "core"]
    prop_of = {c["id"]: c["proposition_id"] for c in cases if c["id"] in labels}
    gold = {i: labels[i]["status"] for i in prop_of}

    # Checkpoints whose label differs from the previous checkpoint of the same proposition
    update_ids, last = set(), {}
    for c in sorted(cases, key=lambda c: (c["proposition_id"], c["checkpoint"])):
        if c["id"] not in gold:
            continue
        if c["proposition_id"] in last and last[c["proposition_id"]] != gold[c["id"]]:
            update_ids.add(c["id"])
        last[c["proposition_id"]] = gold[c["id"]]

    runs = {"baseline_always_TENTATIVE": ({i: "TENTATIVE" for i in gold}, {i: "TENTATIVE" for i in gold})}
    for f in sorted(RUNS.glob("*.jsonl")):
        pred, neg = {}, {}
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["case_id"].endswith(".neg"):
                neg[r["case_id"][:-4]] = r["status"]
            else:
                pred[r["case_id"]] = r["status"]
        runs[f.stem] = (pred, neg)

    sets = {"all": sorted(gold), "human": sorted(i for i in gold if labels[i]["source"] == "human")}
    split_file = Path(__file__).parent / "split.json"
    if split_file.exists():   # dev quests (for designing methods) and test quests (scored once), see split.py
        split = json.loads(split_file.read_text(encoding="utf-8"))
        quest_of = {c["id"]: c["quest"] for c in cases}
        for part in ("dev", "test"):
            sets[part] = sorted(i for i in gold if quest_of[i] in split[part])
    rng = random.Random(0)
    results = {}
    for set_name, ids in sets.items():
        by_prop = defaultdict(list)
        for i in ids:
            by_prop[prop_of[i]].append(i)
        props = sorted(by_prop)
        samples = [[i for p in (rng.choice(props) for _ in props) for i in by_prop[p]] for _ in range(BOOT)]
        covering = {name: r for name, r in runs.items() if all(i in r[0] for i in ids)}   # runs made on the whole set
        acc = {name: [sum(pred.get(i) == gold[i] for i in s) / len(s) for s in samples] for name, (pred, _) in covering.items()}
        print(f"\n=== {set_name} ({len(ids)} core cases, {len(props)} propositions)")
        print(f"{'run':45} {'acc':>5} {'95% CI':>13} {'F1':>5} {'prem':>5} {'caut':>5} {'pol':>5} {'D/T':>5} {'upd':>5} {'neg':>5} {'inv':>5}")
        for name, (pred, neg) in covering.items():
            m = metrics(ids, pred, gold, neg, update_ids)
            lo, hi = sorted(acc[name])[int(0.025 * BOOT)], sorted(acc[name])[int(0.975 * BOOT)]
            m["accuracy_ci95"] = [lo, hi]
            results.setdefault(set_name, {})[name] = m
            fmt = lambda v: "  -  " if v is None else f"{v:5.2f}"
            print(f"{name:45} {m['accuracy']:5.2f} [{lo:4.2f}, {hi:4.2f}] {m['macro_f1']:5.2f} {fmt(m['premature'])} "
                  f"{fmt(m['over_cautious'])} {fmt(m['wrong_polarity'])} {fmt(m['disputed_tentative'])} "
                  f"{fmt(m['update_accuracy'])} {fmt(m['negation_consistency'])} {fmt(m['invalid'])}")
        for x, y in zip(a.compare[::2], a.compare[1::2]):
            if x not in acc or y not in acc:
                continue
            d = sorted(u - v for u, v in zip(acc[x], acc[y]))
            diff = results[set_name][x]["accuracy"] - results[set_name][y]["accuracy"]
            print(f"  {x} - {y}: {diff:+.2f} [{d[int(0.025 * BOOT)]:+.2f}, {d[int(0.975 * BOOT)]:+.2f}]")
            results[set_name].setdefault("_differences", {})[f"{x} - {y}"] = [diff, d[int(0.025 * BOOT)], d[int(0.975 * BOOT)]]
    OUT.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"\nwritten to {OUT.relative_to(ROOT)}")
    print("prem = premature (on uncertain labels), caut = over-cautious and pol = wrong polarity (on settled labels), "
          "D/T = DISPUTED/TENTATIVE confusion, upd = accuracy where the label changes, neg = negation consistency, inv = invalid")


if __name__ == "__main__":
    main()
