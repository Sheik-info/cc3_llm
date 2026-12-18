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

## Annotation (to do)

Annotators read the excerpts of each case and open the full dialogue (`output/dialogues/`) only when in
doubt. If a relevant passage is missing from the excerpts, they give its address in `missing_passage`.
Negated twins are not annotated.
