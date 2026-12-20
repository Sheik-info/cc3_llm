# Spoiler-Free Epistemic Lore Assistance with Small Local LLMs

Course project, *Theory and Practical Applications of Large Language Models*, Université Claude Bernard Lyon 1
(December 2026). Cheikh Ba, Michel Delanoue, Iavosoa Ratoandromanana.

Players of story-driven games often want to check what they have understood of the plot, but a wiki or a
chatbot answers with the whole story and spoils it. This project is a lore assistant for the game
*Infinity Nikki* that:

- answers only from the quest steps the player has already reached (spoiler filter applied before retrieval);
- gives an **epistemic status** instead of yes/no: UNKNOWN, TENTATIVE, DISPUTED, CONFIRMED or REFUTED;
- shows the passages it relies on, so the player can check the answer;
- runs locally on one 8 GB GPU with small open models (Qwen3-8B, nomic-embed) served by LM Studio.

It comes with a benchmark (25 quests, 71 propositions, 276 cases plus negated twins, 63 human labels) to
measure what small models can do on this task.

## Repository

| Path | Content |
|---|---|
| `nikki_kb/` | Collects and parses the community wiki into `data/documents.jsonl` |
| `epistemic/CODEBOOK.md` | Definition of the five statuses and of the borderline cases |
| `epistemic/dataset/` | Quest selection, case definitions, build script, outputs (`dataset.json`, `labels.csv`) |
| `epistemic/annotation/` | Human annotation pages, case selection, adjudications, reference labels |
| `epistemic/benchmark/` | Model runs (`run.py`), combined rule (`combine.py`), scoring (`score.py`), dev/test split |
| `epistemic/rag/` | Spoiler-free retrieval (`retrieval.py`) and its evaluation (`eval_retrieval.py`) |
| `epistemic/demo/` | Local web demo (`server.py`, `index.html`) |

Details of the dataset, annotation and benchmark: [epistemic/README.md](epistemic/README.md).

## Setup

```bash
pip install -r requirements.txt
```

Install [LM Studio](https://lmstudio.ai/), download and load `qwen/qwen3-8b` and
`text-embedding-nomic-embed-text-v1.5`, and start its local server (default `http://127.0.0.1:1234`).

## Run the demo

```bash
python epistemic/rag/retrieval.py      # builds the retrieval index once -> epistemic/rag/index/
python epistemic/demo/server.py        # then open http://127.0.0.1:8000
```

Pick a quest, move the "step reached" slider, type a claim (e.g. *Chroma is unwell (ill or injured).* in
*Behind the Mask*) and press Ask. Each answer takes 10 to 30 seconds (two readings by the model).

## Reproduce the benchmark

```bash
# one run per model and method; --context rag uses retrieval instead of the annotated evidence
python epistemic/benchmark/run.py --model qwen/qwen3-8b --method direct
python epistemic/benchmark/run.py --model qwen/qwen3-8b --method decompose
python epistemic/benchmark/combine.py --model qwen/qwen3-8b          # combined rule, no model call
python epistemic/benchmark/score.py                                 # tables for all/human/dev/test sets
python epistemic/rag/eval_retrieval.py --n 6 --quests test          # retrieval recall and leaks
```

Runs are written to `epistemic/benchmark/runs/`, scores to `epistemic/benchmark/scores.json`.

## Main results (test set, Qwen3-8B, macro-F1 with 95% bootstrap CI)

| System | Macro-F1 | Wrong polarity |
|---|---|---|
| Always TENTATIVE | 0.14 | - |
| Direct | 0.44 [0.36, 0.51] | 0.14 |
| Combined (direct + decompose) | 0.47 [0.39, 0.55] | 0.00 |
| Combined with retrieval (top 6) | 0.31 [0.25, 0.38] | 0.05 |
| Human vs human (39 cases) | 0.68 | - |

Retrieval never returns a passage from a later step (0 leaks), but it costs 0.16 macro-F1: for small
models the bottleneck is reading the evidence, not finding it.
