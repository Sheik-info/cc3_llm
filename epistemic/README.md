# Epistemic status dataset

We test whether a lore assistant (and the LLM behind it) gives the right **epistemic status** of a
claim at a given point of an Infinity Nikki quest: UNKNOWN, TENTATIVE, DISPUTED, CONFIRMED or REFUTED.
The statuses are defined in [`CODEBOOK.md`](CODEBOOK.md), the short version given to models is
[`status_definitions.json`](status_definitions.json).

## Vocabulary

- **Step**: one quest objective as shown in the game's quest log (wiki section `Dialogue > <objective>`).
- **Proposition**: a yes/no in-story claim whose evidence changes during the quest
  (e.g. "Skymo is the scammer who posed as the Saintess to collect Blings.").
- **Evidence**: a short passage (usually a few consecutive lines, within one step) about the proposition,
  located by its address `step`, `first_line`..`last_line` (the numbers printed by `show_quest.py`).
  Only the wiki's `Dialogue` sections are used : besides spoken lines, they also contain actions in
  parentheses and the text of in-game items the player reads during the quest (notes, letters, ledgers).
- **Checkpoint**: a step index, at checkpoint k the player has seen steps 0..k.
- **Case**: a proposition asked at a checkpoint, with the evidence already visible. Each case has a
  negated twin ("Is it false that ...?") whose status follows from the core case.

## Pipeline

All commands run from the repository root and read only `data/documents.jsonl`.

| Step | Command / file | What it does |
|---|---|---|
| 1 | `python epistemic/dataset/shortlist.py` | Ranks the quests that look like an investigation (doubt cues early, revelation cues late) -> `output/shortlist.csv` |
| 2 | `dataset/selected_quests.csv` | Which quests (top 25 of the shorlist) were read and kept, and why |
| 3 | `python epistemic/dataset/show_quest.py "<title>" [first last]` | Prints a quest with `step.line` addresses (used to read quests and locate evidence) |
| 4 | `dataset/cases/<quest>.json` | Definition of the cases: propositions, questions, evidence addresses, checkpoints. Drafted by agents reading each quest and reviewed by human |
| 5 | `python epistemic/dataset/build_cases.py` | Builds the cases -> `output/` |

### Rules applied by `build_cases.py`

- **Rule 1 (no spoiling question)**: a checkpoint with no visible evidence is dropped when the
  proposition names something (capitalised name) that does not appear in the dialogue of steps 0..k.
- **Rule 2 (what every player sees)**: lines that depend on a player choice are removed from the
  evidence (indented lines under a `[Choice]` or an `(If ...)` condition, except `(Correct Answer)` choices that everyone must pick).
  Every passage inside a `[Branch: ...]` block (a part of the story that depends on an earlier
  choice, written one version after the other by the wiki) is dropped.
- **Rule 3 (status must be able to change)**: a proposition left with fewer than 2 checkpoints after
  rules 1 and 2 is dropped.
- Checkpoints that end up with exactly the same visible evidence are merged.
- Known limitation: evidence from optional steps is kept, although a player may skip them.

Every automatic decision is listed in `output/build_log.txt`.

## Annotation

Annotating all 276 cases by hand was not possible, so humans label a chosen part of them and the rest
gets the label of 3 LLM agents. The method follows the literature on LLM-assisted annotation: LLM labels
must be validated against human labels on the task itself ([Pangakis et al. 2023](https://arxiv.org/abs/2306.00176)),
disagreement between repeated LLM runs flags the hard cases (same paper), and humans must not see the LLM
labels while annotating, because a wrong LLM label lowers their accuracy
([Wang et al., CHI 2024](https://megagon.ai/human-llm-collab-annote-thru-llm-labels/)).

| Step | Command / file | What it does |
|---|---|---|
| 1 | 3 agents (2 Opus, 1 Sonnet) | Each labels all 276 cases independently with the codebook |
| 2 | `python epistemic/annotation/select_cases.py <agents_dir> <strata.json>` | Chooses the cases for humans -> `annotation/assignments.json` (case ids only) |
| 3 | `python epistemic/annotation/build_page.py [A\|B\|cross]` | Builds the offline annotation page of one annotator -> `dataset/output/annotation_<name>.html` |
| 4 | `dataset/output/annotations_*.csv` | Human answers exported from the page |
| 5 | `annotation/adjudications.csv` | Status agreed by the two annotators, after discussion, where they disagreed |
| 6 | `python epistemic/annotation/make_labels.py <agents_dir> <strata.json>` | Builds the reference labels -> `dataset/output/labels.csv`, and prints the agreement figures |

**Choice of the cases (step 2).** All 49 hard cases (the agents disagree, or one flags a badly posed case)
plus 100 cases where the 3 agents agree, drawn at random by status with at least 15 per status, so that rare
statuses are checked too. 30 of them are for both annotators (agreement between humans), the rest is split
by proposition. The seed is fixed. `assignments.json` holds no agent label, so annotators cannot be influenced.

**The page (step 3).** One case per screen: the excerpts seen so far, the five statuses, the full dialogue
limited to steps 0..checkpoint, and an optional comment. Answers are saved in the browser; "Export answers"
writes `annotations_<name>_<page>.csv` (case_id, annotator, status, answer, comment), which "Import" can
reload. Without an argument the page holds all 276 cases.

Rules for annotators: judge only from steps 0..checkpoint, no discussion with the other annotator before
both are done, no AI help, and when hesitating pick the less committed status. Negated twins are not
annotated. Agent labels are never shown to annotators.

**Reference labels (step 6).** `labels.csv` has one row per case and a `source` column:
- `human`: labelled by at least one human, after adjudication (**gold**);
- `agents`: not labelled by a human, the status given by at least 2 of the 3 agents (**silver**).

Every model is scored twice: on all rows, and on the `human` rows only. The `human` rows are the
independent measure: the agent labels contain errors, and they come from anthropic model's, so they may favour
models that reason like it.


### Results so far

| Measure | Value |
|---|---|
| Cases labelled by humans | 63 of 149 chosen (time ran out), from 12 of the 25 quests |
| Agreement between the 2 humans (before discussion) | 27/39, Cohen's kappa 0.61 (bootstrap 95% CI 0.42-0.78), macro-F1 0.68 |
| Human vs agents, cases where the 3 agents agree | 35/40 = 87.5% (95% CI +/- 10 points) |
| Human vs agent majority, hard cases | 9/23 |

### Limitations

- Few human labels
- The human rows are not a random sample: they come from the first 12 quests (alphabetical order of the
  page) and over-represent hard cases (23/63 against 49/276 in the dataset), so scores on them are lower
  than on the whole dataset.
- About 13% of the agents unanimous labels are wrong (mostly on TENTATIVE), so the silver rows are noisy.

## Benchmark

| Step | Command / file | What it does |
|---|---|---|
| 1 | `benchmark/split.py` -> `split.json` | Splits the quests: 6 dev quests (53 cases, used to design methods), 19 test quests (223 cases, all human labels), seed 0 |
| 2 | `python epistemic/benchmark/run.py --model <id> --method <m> [--context oracle\|rag] [--quests dev\|test]` | Asks a model served by LM Studio the status of every case -> `benchmark/runs/<model>__<method>[_rag].jsonl` |
| 3 | `python epistemic/benchmark/combine.py --model <id> [--suffix _rag]` | Combined rule from the direct and decompose runs, no model call |
| 4 | `python epistemic/benchmark/score.py [--compare A B ...]` | Scores every run on the all / human / dev / test sets -> `benchmark/scores.json` |

**Methods.** `direct`: the model reads the passages and the five definitions and picks a status
(`reordered` and `paraphrase` change only the prompt). `decompose`: the model lists the statements bearing on
the proposition, with their stance and kind; `rules.py` computes the status. `combined`: if direct and
decompose agree the status is kept, otherwise the less committed one (CONFIRMED against REFUTED gives TENTATIVE).

**Metrics.** Main metric: macro-F1 over the five statuses (always TENTATIVE already reaches 0.56 accuracy).
Serious errors: wrong polarity (CONFIRMED for REFUTED or the reverse, on settled cases) and premature
commitment (CONFIRMED/REFUTED on uncertain cases). Diagnostics: recall per status, accuracy where the label
changes, negation consistency, accuracy. 95% confidence intervals: bootstrap over propositions (2000
resamples); a difference is kept only if its interval excludes 0.

## Retrieval (RAG)

`python epistemic/rag/retrieval.py` cuts every quest into chunks of 5 dialogue lines (stride 3) that never
cross a step, and embeds them with nomic-embed (3,732 chunks, stored as a numpy array in `rag/index/`, not
committed). For a player at step k, only chunks of the same quest with step <= k are candidates: the filter
is applied before ranking. Candidates are ranked by BM25 and embedding cosine, fused with reciprocal rank
fusion; the top 6 are given to the model in story order.

`python epistemic/rag/eval_retrieval.py --n 6 --quests test` measures how many annotated evidence
passages are retrieved (52%, 61% of the latest one) and checks for leaks (0).

## Demo

`python epistemic/demo/server.py` (needs qwen3-8b and nomic-embed loaded in LM Studio, and the index built)
serves `demo/index.html` on http://127.0.0.1:8000: pick a quest and a step, ask a claim, get the status,
one sentence, the two readings and the passages with their step.

