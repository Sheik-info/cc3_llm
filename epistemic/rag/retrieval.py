"""Spoiler-free hybrid retrieval over the quest dialogues.

Chunks: windows of WINDOW consecutive dialogue lines inside one step (stride STRIDE), so a chunk never spans two
steps. Spoiler filter: for a player at step k of a quest, only chunks of that quest with step <= k are candidates;
the filter is applied before ranking, so a later passage can never be retrieved. Ranking: BM25 and nomic
embeddings (cosine), fused by reciprocal rank fusion. The index is small (a few thousand chunks): it is kept in
memory as a numpy array, no vector database is needed.

Build the index once, with the embedding model available in LM Studio:
    python epistemic/rag/retrieval.py
It writes epistemic/rag/index/ (chunks.json, embeddings.npy; not committed, rebuilt from the dialogues).
"""
import collections
import json
import math
import re
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DIALOGUES = ROOT / "epistemic" / "dataset" / "output" / "dialogues"
INDEX = Path(__file__).parent / "index"
BASE_URL = "http://127.0.0.1:1234/v1"
EMBED_MODEL = "text-embedding-nomic-embed-text-v1.5"
WINDOW, STRIDE, RRF_K = 5, 3, 60
LINE = re.compile(r"^(\d+)\.(\d+)\t(.*)$")
TOKEN = re.compile(r"[a-z0-9']+")
STOP = set("a an the of to in on at and or is was were be been it its this that did does do for with as by from into "
           "about what who whom which why how are has have had i you he she they we me my your there".split())


def tokens(text):
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


def build_chunks():
    chunks = []
    for path in sorted(DIALOGUES.glob("*.txt")):
        steps = collections.defaultdict(list)
        for line in path.read_text(encoding="utf-8").splitlines():
            m = LINE.match(line)
            if m and m.group(3).strip():
                steps[int(m.group(1))].append((int(m.group(2)), m.group(3).strip()))
        for step, lines in sorted(steps.items()):
            for start in range(0, max(1, len(lines) - WINDOW + STRIDE), STRIDE):
                part = lines[start:start + WINDOW]
                if part:
                    chunks.append({"id": f"{path.stem}.s{step}.l{part[0][0]}", "quest_file": path.stem, "step": step,
                                   "lines": [part[0][0], part[-1][0]], "text": "\n".join(t for _, t in part)})
    return chunks


def embed(texts, batch=64):
    out = []
    for i in range(0, len(texts), batch):
        req = urllib.request.Request(BASE_URL + "/embeddings", json.dumps({"model": EMBED_MODEL, "input": texts[i:i + batch]}).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            out += [x["embedding"] for x in sorted(json.load(r)["data"], key=lambda x: x["index"])]
    v = np.array(out, dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


class Retriever:
    def __init__(self):
        self.chunks = json.loads((INDEX / "chunks.json").read_text(encoding="utf-8"))
        self.emb = np.load(INDEX / "embeddings.npy")
        self.toks = [tokens(c["text"]) for c in self.chunks]
        self.by_quest = collections.defaultdict(list)
        for i, c in enumerate(self.chunks):
            self.by_quest[c["quest_file"]].append(i)

    def _bm25(self, query, pool, k1=1.5, b=0.75):
        # statistics over the candidate pool only, so passages the player has not reached have no influence
        docs = [self.toks[i] for i in pool]
        avg = sum(map(len, docs)) / len(docs)
        df = collections.Counter(t for d in docs for t in set(d))
        q = tokens(query)
        scores = []
        for d in docs:
            tf = collections.Counter(d)
            scores.append(sum(math.log(1 + (len(docs) - df[t] + .5) / (df[t] + .5)) * tf[t] * (k1 + 1)
                              / (tf[t] + k1 * (1 - b + b * len(d) / avg)) for t in q if t in tf))
        return scores

    def search(self, query, quest_file, max_step, n=6):
        """The n best chunks of quest_file with step <= max_step, returned in story order."""
        pool = [i for i in self.by_quest[quest_file] if self.chunks[i]["step"] <= max_step]
        if not pool:
            return []
        qv = embed(["search_query: " + query])[0]
        fused = collections.Counter()
        for scores in (self._bm25(query, pool), [float(self.emb[i] @ qv) for i in pool]):
            for rank, j in enumerate(sorted(range(len(pool)), key=lambda j: -scores[j])):
                fused[pool[j]] += 1 / (RRF_K + rank)
        top = [i for i, _ in fused.most_common(n)]
        return [self.chunks[i] for i in sorted(top, key=lambda i: (self.chunks[i]["step"], self.chunks[i]["lines"][0]))]


if __name__ == "__main__":
    chunks = build_chunks()
    INDEX.mkdir(exist_ok=True)
    (INDEX / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    np.save(INDEX / "embeddings.npy", embed(["search_document: " + c["text"] for c in chunks]))
    print(f"{len(chunks)} chunks indexed from {len(list(DIALOGUES.glob('*.txt')))} quests")
