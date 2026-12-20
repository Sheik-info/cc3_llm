"""Demo of the spoiler-free lore assistant: a local page where the player picks a quest, the step reached and asks
a yes/no question; the answer is an epistemic status, one sentence, and the passages it is based on.

Pipeline: spoiler-free retrieval (epistemic/rag/retrieval.py, quest steps <= the step reached) -> the direct and
decompose judgements of the model -> combined status (epistemic/benchmark/combine.py).

Usage, with the model and the embedding model loaded in LM Studio and the RAG index built:
    python epistemic/demo/server.py [--model qwen/qwen3-8b] [--port 8000]
then open http://127.0.0.1:8000
"""
import argparse
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "epistemic" / "benchmark"), str(ROOT / "epistemic" / "rag")]
from combine import least_committed  # noqa: E402
from retrieval import DIALOGUES, Retriever  # noqa: E402
from rules import decide  # noqa: E402
from run import DATASET, RAG_N, chat, decompose_messages, direct_messages  # noqa: E402

PAGE = Path(__file__).parent / "index.html"
STEP = re.compile(r"^=== STEP (\d+): (.*)$")


def quests():
    out = []
    for path in sorted(DIALOGUES.glob("*.txt")):
        steps = [{"step": int(m.group(1)), "heading": m.group(2).split(" > ")[-1]}
                 for m in map(STEP.match, path.read_text(encoding="utf-8").splitlines()) if m]
        out.append({"id": path.stem, "name": path.stem.replace("_", " "), "steps": steps})
    return out


def answer(question, quest, step, model, retriever, d):
    chunks = retriever.search(question, quest, step, RAG_N)
    case = {"proposition": question, "accessible_evidence_ids": [c["id"] for c in chunks]}
    passages = {c["id"]: c for c in chunks}
    direct = chat(BASE, model, *direct_messages(case, passages, d), 300)
    statements = chat(BASE, model, *decompose_messages(case, passages, d), 300).get("statements", [])
    status = least_committed([direct.get("status"), decide(statements, len(chunks))])
    return {"status": status, "answer": direct.get("answer", ""), "direct": direct.get("status"),
            "decompose": decide(statements, len(chunks)),
            "passages": [{"n": i, "step": c["step"], "text": c["text"]} for i, c in enumerate(chunks, 1)]}


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/quests":
            self._send(QUESTS)
        else:
            self._send(PAGE.read_bytes(), "text/html")

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            self._send(answer(q["question"].strip(), q["quest"], int(q["step"]), MODEL, RETRIEVER, D))
        except Exception as ex:
            self._send({"error": f"{type(ex).__name__}: {ex}"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default="qwen/qwen3-8b")
    p.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    MODEL, BASE, QUESTS = a.model, a.base_url, quests()
    RETRIEVER, D = Retriever(), json.loads(DATASET.read_text(encoding="utf-8"))
    print(f"open http://127.0.0.1:{a.port}")
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()
