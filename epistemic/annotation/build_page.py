"""Build the offline annotation page from the dataset.

Reads epistemic/dataset/output/dataset.json and data/documents.jsonl,
and writes epistemic/dataset/output/annotation.html.
With an annotator name (A, B, or another key of assignments.json), only those's cases from assignments.json 
are kept and the page is written to annotation_<name>.html.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATASET = ROOT / "epistemic" / "dataset" / "output" / "dataset.json"
OUT_DIR = ROOT / "epistemic" / "dataset" / "output"
ASSIGNMENTS = HERE / "assignments.json"


def main():
    if not DATASET.exists():
        sys.exit("dataset.json not found: run python epistemic/dataset/build_cases.py first")
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    docs = {json.loads(l)["title"]: json.loads(l) for l in (ROOT / "data" / "documents.jsonl").read_text(encoding="utf-8").splitlines()}

    # Only core cases are annotated: a negated twin's status follows from its core case
    core = [c for c in dataset["cases"] if c["split"] == "core"]
    who = sys.argv[1] if len(sys.argv) > 1 else ""
    if who:
        keep = set(json.loads(ASSIGNMENTS.read_text(encoding="utf-8"))[who])
        core = [c for c in core if c["id"] in keep]
    out = OUT_DIR / (f"annotation_{who}.html" if who else "annotation.html")
    cases = [{"id": c["id"], "quest": c["quest"], "pid": c["proposition_id"].split(".", 1)[1],
              "proposition_id": c["proposition_id"], "proposition": c["proposition"], "checkpoint": c["checkpoint"],
              "checkpoint_heading": c["checkpoint_heading"], "evidence_ids": c["accessible_evidence_ids"]} for c in core]
    evidence = {e["id"]: {"step": e["step"], "text": e["text"]} for e in dataset["evidence"]}

    # Full dialogue of each quest; the page only shows the steps up to the case's checkpoint
    dialogues = {}
    for quest in {c["quest"] for c in core}:
        steps = [s for s in docs[quest]["sections"] if s["heading"].startswith("Dialogue")]
        dialogues[quest] = [{"heading": s["heading"], "lines": s["text"].splitlines()} for s in steps]

    # The version is also the browser storage key, so each annotator's page keeps its own answers
    data = {"version": dataset["version"] + (f"-{who}" if who else ""), "status_definitions": dataset["status_definitions"],
            "cases": cases, "evidence": evidence, "dialogues": dialogues}
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")  # keep the JSON from closing the script tag
    page = (HERE / "template.html").read_text(encoding="utf-8").replace("__DATA__", payload)
    out.write_text(page, encoding="utf-8")
    print(f"{len(cases)} cases written to {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
