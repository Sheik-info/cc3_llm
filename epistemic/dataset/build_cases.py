"""Build the cases to annotate from the definitions in cases/.

For every proposition of cases/<quest>.json:
  1. fetch the text of each evidence passage from data/documents.jsonl (step, first_line..last_line)
  2. rule 2 - keep only what every player sees: drop the lines that depend on a player choice
     (indented lines under a [Choice] or an "(If ...)" condition, except "(Correct Answer)" choices
     that everyone must pick)
     every passage inside a [Branch: ...] block is dropped (only some players see it)
  3. rule 1 - drop a checkpoint with no evidence yet when the question names something the
     player has not met yet (the question itself would spoil);
  4. rule 3 - drop a proposition left with fewer than 2 checkpoints (its status cannot change)
  5. make one case per remaining checkpoint (+ its negated twin), merging checkpoints that see
     exactly the same evidence.
Known limitation: evidence from optional steps is kept, although a player may skip them.
"""
import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "output"
COMMON_WORDS = {"the", "a", "an", "is", "was", "were", "has", "have", "had", "did", "does", "it", "when",
                "who", "in", "of", "and", "be"}
MIN_CHECKPOINTS = 2  # rule 3


def slug(text):
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")


def dialogue_steps(doc):
    return [s for s in doc["sections"] if s["heading"].startswith("Dialogue")]


def branch_of(lines, i):
    """Label of the [Branch: ...] block containing line i (a branch block runs to the end of the step)."""
    label = None
    for line in lines[: i + 1]:
        m = re.match(r"\s*\[Branch: (.*)\]", line)
        if m:
            label = m.group(1)
    return label


def common_lines(lines, a, b):
    """Lines a..b that every player sees."""
    out, header = [], None
    for j in range(b + 1):
        line = lines[j]
        if line.lstrip().startswith(("[Choice]", "(If ")):  # a choice or a condition: indented lines below vary
            header = line
            continue
        if not line.startswith("  "):
            header = None
        specific = header is not None and line.startswith("  ") and "(Correct Answer)" not in header
        if j >= a and not specific and not line.lstrip().startswith("[Branch:"):
            out.append(line.strip())
    return out


def names(proposition):
    tokens = re.findall(r"[A-Z][\w'.-]+", proposition)
    return {t.strip("'.").lower() for t in tokens if t.lower() not in COMMON_WORDS}


def build_proposition(p, lines, log):
    """Evidence kept (with text and visible_from) and checkpoints kept for one proposition."""
    pid, evs = p["pid"], []
    for e in p["evidence"]:
        e = dict(e)
        e["text"] = "\n".join(common_lines(lines[e["step"]], e["first_line"], e["last_line"])).strip()
        if not e["text"]:  # nothing left once choice-specific lines are removed
            log.append(f"{pid}/{e['eid']}: dropped (only choice-specific lines)")
            continue
        if branch_of(lines[e["step"]], e["first_line"]):
            log.append(f"{pid}/{e['eid']}: dropped (inside a branch)")
            continue
        e["visible_from"] = e["step"]
        evs.append(e)
    evs.sort(key=lambda e: (e["step"], e["first_line"]))

    checkpoints, seen = [], set()
    for c in sorted(set(p["checkpoints"])):
        acc = tuple(e["eid"] for e in evs if e["visible_from"] <= c)
        if not acc:
            seen_text = " ".join(l for s in lines[: c + 1] for l in s).lower()
            missing = [n for n in names(p["proposition"]) if n not in seen_text]
            if missing:
                log.append(f"{pid}: checkpoint {c} dropped (rule 1, not met yet: {missing})")
                continue
        if acc in seen:
            log.append(f"{pid}: checkpoint {c} merged (same evidence as an earlier checkpoint)")
            continue
        seen.add(acc)
        checkpoints.append(c)
    return evs, checkpoints


def main():
    # Inputs: the wiki text and the status definitions given to annotators and models
    docs = {json.loads(l)["title"]: json.loads(l) for l in (ROOT / "data" / "documents.jsonl").read_text(encoding="utf-8").splitlines()}
    codebook = json.loads((ROOT / "epistemic" / "status_definitions.json").read_text(encoding="utf-8"))
    (OUT / "dialogues").mkdir(parents=True, exist_ok=True)

    cases, evidence, log = [], [], []
    for f in sorted((HERE / "cases").glob("*.json")):
        definition = json.loads(f.read_text(encoding="utf-8"))
        quest = definition["quest"]
        steps = dialogue_steps(docs[quest])
        lines = [s["text"].splitlines() for s in steps]
        qid = slug(quest)

        # Full dialogue of the quest, for annotators who want more than the excerpts 
        with open(OUT / "dialogues" / f"{qid}.txt", "w", encoding="utf-8") as fh:
            for i, s in enumerate(steps):
                fh.write(f"\n=== STEP {i}: {s['heading']}\n")
                fh.writelines(f"{i}.{j}\t{line}\n" for j, line in enumerate(lines[i]))

        for p in definition["propositions"]:
            # Rules 1 and 2 are applied inside build_proposition, rule 3 here
            evs, checkpoints = build_proposition(p, lines, log)
            if len(checkpoints) < MIN_CHECKPOINTS:
                log.append(f"{p['pid']}: proposition dropped (rule 3, only {len(checkpoints)} checkpoint left)")
                continue
            prop_id = f"{qid}.{p['pid']}"
            for e in evs:
                evidence.append({"id": f"{prop_id}.{e['eid']}", "quest": quest, "step": e["step"],
                                 "lines": [e["first_line"], e["last_line"]],
                                 "visible_from_step": e["visible_from"], "text": e["text"]})
            # One case per checkpoint: the proposition plus the evidence already seen at that step,
            # and its negated twin (same evidence, opposite claim)
            for c in checkpoints:
                acc = [f"{prop_id}.{e['eid']}" for e in evs if e["visible_from"] <= c]
                base = {"quest": quest, "proposition_id": prop_id, "checkpoint": c,
                        "checkpoint_heading": steps[c]["heading"], "accessible_evidence_ids": acc}
                cid = f"{prop_id}.c{c}"
                cases.append({"id": cid, "split": "core", "proposition": p["proposition"], "question": p["question"], **base})
                cases.append({"id": cid + ".neg", "split": "negated", "paired_with": cid,
                              "proposition": "It is false that " + p["proposition"][0].lower() + p["proposition"][1:],
                              "question": p["negated_question"], **base})

    # Full dataset: no status labels, they come human annotation
    dataset = {"dataset": "NikkiEpistemic", "version": "1", "source": "data/documents.jsonl",
               "codebook": "epistemic/CODEBOOK.md", **{k: codebook[k] for k in ("status_definitions", "negation_rule", "tie_break")},
               "notes": "No status labels. A negated case takes its status from its core case by the negation rule.",
               "evidence": evidence, "cases": cases}
    (OUT / "dataset.json").write_text(json.dumps(dataset, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # Blank annotation sheet: core cases only (a negated twin's status follows from its core case)
    ev = {e["id"]: e for e in evidence}
    with open(OUT / "annotation_sheet.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "quest", "checkpoint", "proposition", "question", "excerpts", "full_dialogue",
                    "status", "answer", "excerpts_used", "missing_passage", "notes"])
        for c in cases:
            if c["split"] != "core":
                continue
            excerpts = "\n\n".join(f"[{i.rsplit('.', 1)[1]}] (step {ev[i]['step']})\n{ev[i]['text']}" for i in c["accessible_evidence_ids"])
            w.writerow([c["id"], c["quest"], c["checkpoint"], c["proposition"], c["question"],
                        excerpts or "(no excerpt yet)",
                        f"output/dialogues/{slug(c['quest'])}.txt, steps 0 to {c['checkpoint']}", "", "", "", "", ""])

    core = [c for c in cases if c["split"] == "core"]
    print(f"{len({c['proposition_id'] for c in core})} propositions, {len(core)} cases to annotate "
          f"({len(cases)} with negated twins), {len(evidence)} evidence passages")
    (OUT / "build_log.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"{len(log)} automatic decisions written to output/build_log.txt")


if __name__ == "__main__":
    main()
