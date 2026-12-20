"""Ask a local model (LM Studio) the epistemic status of every case, with the visible evidence given (oracle).

Methods:
- direct: the model reads the excerpts and the status definitions and chooses the status (baseline).
- paraphrase: same as direct with other wording and status order (robustness of the baseline).
- reordered: exactly direct with the statuses listed in reverse order (effect of the order alone).
- decompose: the model only fills one small record per statement bearing on the proposition
  (who, for or against, what kind of statement), the status is then computed by fixed rules
  taken from the codebook (see rules.py). Small models are asked local questions and the logic is in code.

"""
import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rules import KINDS, STANCES, decide  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "epistemic" / "dataset" / "output" / "dataset.json"
RUNS = ROOT / "epistemic" / "benchmark" / "runs"
STATUSES = ["UNKNOWN", "TENTATIVE", "DISPUTED", "CONFIRMED", "REFUTED"]
PROMPT_VERSION = "1"
RAG_N = 6   # chunks given to the model, fixed before measuring retrieval


def excerpts_text(case, evidence):
    return "\n\n".join(f"[E{n}] (step {evidence[i]['step']})\n{evidence[i]['text']}"
                       for n, i in enumerate(case["accessible_evidence_ids"], 1)) or "(no passage)"


def direct_messages(case, evidence, d):
    defs = "\n".join(f"- {s}: {d['status_definitions'][s]}" for s in STATUSES)
    system = ("You judge the epistemic status of a proposition in the story of the game Infinity Nikki, at the point "
              "the player has reached. Use only the passages given, never outside knowledge.\n"
              f"Statuses:\n{defs}\n{d['negation_rule']}\n{d['tie_break']}\n"
              'Answer with a JSON object: {"status": one of the five statuses, "answer": one short sentence}.')
    user = f"Proposition: {case['proposition']}\n\nPassages seen so far, in story order:\n{excerpts_text(case, evidence)}"
    return system, user, {"type": "object", "properties": {"status": {"type": "string", "enum": STATUSES},
                                                         "answer": {"type": "string"}},
                          "required": ["status", "answer"]}


def paraphrase_messages(case, evidence, d):
    """Same information as direct, other wording and status order: checks that results do not hang on the wording."""
    defs = "\n".join(f"- {s}: {d['status_definitions'][s]}" for s in reversed(STATUSES))
    system = ("You are given passages from the story of Infinity Nikki that the player has already seen. "
              "Decide which status best describes the proposition at this point of the story. Rely only on the passages.\n"
              f"Possible statuses:\n{defs}\n{d['negation_rule']}\n{d['tie_break']}\n"
              'Reply in JSON: {"status": one of the statuses above, "answer": one short sentence}.')
    user = f"Passages already seen, in story order:\n{excerpts_text(case, evidence)}\n\nProposition: {case['proposition']}"
    return system, user, direct_messages(case, evidence, d)[2]


def reordered_messages(case, evidence, d):
    """Exactly the direct prompt with the statuses listed in reverse order: isolates the effect of the order."""
    system, user, schema = direct_messages(case, evidence, d)
    direct_defs = "\n".join(f"- {s}: {d['status_definitions'][s]}" for s in STATUSES)
    reversed_defs = "\n".join(f"- {s}: {d['status_definitions'][s]}" for s in reversed(STATUSES))
    return system.replace(direct_defs, reversed_defs), user, schema


def decompose_messages(case, evidence, d):
    kinds = "\n".join(f"- {k}: {v}" for k, v in KINDS.items())
    system = ("You read passages from the game Infinity Nikki and list the statements that bear DIRECTLY on a given "
              "proposition (about this exact proposition, not a related one). Use only the passages given.\n"
              "For each such statement give: the passage id, the speaker, a short quote, the stance "
              "(supports = says or shows the proposition is true; contradicts = says or shows it is false), and its kind:\n"
              f"{kinds}\n"
              "List nothing if no statement bears directly on the proposition. Do not decide the final answer.")
    user = f"Proposition: {case['proposition']}\n\nPassages, in story order:\n{excerpts_text(case, evidence)}"
    item = {"type": "object", "properties": {
        "passage": {"type": "string"}, "speaker": {"type": "string"}, "quote": {"type": "string"},
        "stance": {"type": "string", "enum": STANCES}, "kind": {"type": "string", "enum": list(KINDS)}},
        "required": ["passage", "speaker", "quote", "stance", "kind"]}
    return system, user, {"type": "object", "properties": {"statements": {"type": "array", "items": item}},
                          "required": ["statements"]}


def chat(base_url, model, system, user, schema, timeout):
    if "qwen3" in model:
        user += " /no_think"   # same setting for every model: no hidden reasoning
    body = {"model": model, "temperature": 0, "max_tokens": 1500,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "out", "strict": True, "schema": schema}}}
    req = urllib.request.Request(base_url + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        content = json.loads(r.read())["choices"][0]["message"]["content"]
    return json.loads(re.sub(r"(?s)<think>.*?</think>", "", content).strip())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True)
    p.add_argument("--method", choices=["direct", "reordered", "paraphrase", "decompose"], required=True)
    p.add_argument("--context", choices=["oracle", "rag"], default="oracle")
    p.add_argument("--quests", choices=["all", "dev", "test"], default="all", help="only the dev or test quests (split.json)")
    p.add_argument("--rag-n", type=int, default=RAG_N, help="chunks given to the model with --context rag")
    p.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    p.add_argument("--limit", type=int, default=0, help="only the first N cases (for a quick test)")
    p.add_argument("--timeout", type=int, default=300)
    a = p.parse_args()

    d = json.loads(DATASET.read_text(encoding="utf-8"))
    evidence = {e["id"]: e for e in d["evidence"]}
    cases = d["cases"]
    if a.quests != "all":
        keep = set(json.loads((Path(__file__).parent / "split.json").read_text(encoding="utf-8"))[a.quests])
        cases = [c for c in cases if c["quest"] in keep]
    cases = cases[:a.limit] if a.limit else cases
    if a.context == "rag":
        sys.path.insert(0, str(ROOT / "epistemic" / "rag"))
        from retrieval import Retriever
        retriever = Retriever()
    RUNS.mkdir(parents=True, exist_ok=True)
    suffix = "" if a.context == "oracle" else "_rag" if a.rag_n == RAG_N else f"_rag{a.rag_n}"
    out = RUNS / f"{a.model.replace('/', '_')}__{a.method}{suffix}.jsonl"
    done = {json.loads(l)["case_id"] for l in out.read_text(encoding="utf-8").splitlines()} if out.exists() else set()
    build = {"direct": direct_messages, "paraphrase": paraphrase_messages,
             "reordered": reordered_messages, "decompose": decompose_messages}[a.method]

    with out.open("a", encoding="utf-8") as f:
        for n, case in enumerate(cases, 1):
            if case["id"] in done:
                continue
            rec = {"case_id": case["id"], "model": a.model, "method": a.method, "prompt_version": PROMPT_VERSION, "context": a.context}
            start = time.time()
            try:
                if a.context == "rag":   # the retrieved chunks take the place of the hand-picked evidence
                    chunks = retriever.search(case["proposition"], case["proposition_id"].split(".")[0], case["checkpoint"], a.rag_n)
                    rec["retrieved"] = [ch["id"] for ch in chunks]
                    case = {**case, "accessible_evidence_ids": rec["retrieved"]}
                    passages = {ch["id"]: ch for ch in chunks}
                else:
                    passages = evidence
                result = chat(a.base_url, a.model, *build(case, passages, d), a.timeout)
                rec["output"] = result
                if a.method != "decompose":
                    rec["status"] = result["status"] if result.get("status") in STATUSES else None
                else:
                    rec["status"] = decide(result.get("statements", []), len(case["accessible_evidence_ids"]))
            except Exception as ex:   # kept and counted as a wrong answer when scoring
                rec["status"], rec["error"] = None, f"{type(ex).__name__}: {ex}"
            rec["seconds"] = round(time.time() - start, 1)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{n}/{len(cases)} {case['id']}: {rec['status']} ({rec['seconds']}s)", file=sys.stderr)


if __name__ == "__main__":
    main()
