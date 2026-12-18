# Codebook

This codebook defines how we label the **epistemic status** of a proposition at a given point of an Infinity Nikki quest. A shorter version of the same definitions is given to the models (`status_definitions.json`).

The label is **not** about what is true in the game's final story. It is about **what the player can hold as established, given only what they have seen so far**.

---

## 1. What we annotate

Each case has:
- a **question**, which states one exact **proposition** (e.g. "Was the Guardian Beast taken to Parkya Crater Lake?");
- a **checkpoint**: a point of progress in the quest;
- the **accessible passages**: every dialogue passage of that quest seen up to the checkpoint.

For each case, the annotator gives:
- `status`: one of the 5 labels below.
- `answer`: one or two sentences. For TENTATIVE, the answer **must say which way the evidence leans** (for or against).
- `evidence_ids`: the passages actually used.

**Only the accessible passages are used.** Knowledge of the game, later passages, the wiki synopsis and personal guesses are ignored.

---

## 2. The five statuses

| Status | Definition | Short test |
|---|---|---|
| **UNKNOWN** | The passages give no directional evidence for or against the exact proposition. | "Nothing points either way." |
| **TENTATIVE** | There is evidence leaning one way (a report, a suspicion, a hedged hypothesis, circumstantial clues) but nothing settles the proposition, and there is no explicit two-sided conflict (see DISPUTED). | "There is a lead, not a proof." |
| **DISPUTED** | One in-story source **asserts** the proposition, another **asserts** its negation (see 4.2 for what counts as an assertion), the two cannot both be true, and nothing settles which one is right. | "Two sources say opposite things, unresolved." |
| **CONFIRMED** | An observation, an in-story resolution or a firm accepted deduction establishes the proposition. | "The game establishes it." |
| **REFUTED** | An observation, an in-story resolution or a firm accepted deduction establishes the negation of the proposition. | "The game establishes the opposite." |

UNKNOWN, TENTATIVE and DISPUTED are **uncertain**. CONFIRMED and REFUTED are **settled**.

---

## 3. Decision procedure

The questions are applied in order. The first one that applies decides the label.

1. **Is the exact proposition settled?** It is settled if:
   - something is **observed** in the passages (the player sees it happen or sees the proof);
   - or a character states a **firm resolution** that the story treats as accepted;
   - or the **Clue Notebook** or the protagonist states a **firm conclusion**, without "maybe", "might" or "perhaps".

   If it is settled in favour -> **CONFIRMED**. If it is settled against -> **REFUTED**.
2. **Is there an explicit two-sided conflict?** That needs **both**:
   - (a) a source that **asserts** the proposition, and a source that **asserts** its negation. An assertion is a statement presented as true by its speaker (see 4.2). A *reported* claim ("the Docilists said they took it there") counts as an assertion by the original source. Clues that the annotator must interpret, hedged guesses and mere doubts do not count.
   - (b) the two assertions **cannot both be true**.

   If both hold -> **DISPUTED**.
3. **Is there any directional evidence?** This covers a report, a rumour, a suspicion, a hedged hypothesis ("it might have been…") or circumstantial clues.

   If there is -> **TENTATIVE**, and the answer says which way it leans.
4. Otherwise -> **UNKNOWN**.

**When hesitating between two labels, choose the less committed one:**
- between DISPUTED and TENTATIVE -> TENTATIVE;
- between TENTATIVE and CONFIRMED or REFUTED -> TENTATIVE;
- between TENTATIVE and UNKNOWN -> decide on whether the evidence has a direction.

Why this definition of DISPUTED? Judging whether one side "outweighs" the other is subjective, and this is exactly where annotations diverged. Two **incompatible assertions** can be checked in the text. DISPUTED is **not** decided by weighing which source is more credible: if both sides assert, the case is DISPUTED until the story settles it.

---

## 4. Special rules

### 4.1 Reports are not facts
"X says that P" establishes that X **said** P, not that P is true. A report alone gives **TENTATIVE**, unless the story later confirms it.

### 4.2 Assertions and hedging
An **assertion** is a statement the speaker presents as true, including:
- a plain statement ("It's not there.");
- a confident judgement backed by a reason ("It **shouldn't** be in the lake. Nothing can survive there.");
- a denial of someone else's claim ("I never saw it there, and it can't be there.").

A **hedged** statement is marked by "might", "maybe", "perhaps", "I wonder if", "it seems", or is a question ("Don't tell me it was a ghost?").
- A hedged statement is **never** enough for CONFIRMED or REFUTED.
- A hedged statement does **not** count as an assertion for DISPUTED. It gives at most TENTATIVE.
- "Should / shouldn't" followed by a reason counts as an **assertion**, not as hedging.
- An assertion for DISPUTED is not enough for CONFIRMED or REFUTED: those need an observation, an accepted resolution or a firm conclusion (4.3).

### 4.3 Firm conclusions of the protagonist or the Clue Notebook
When Nikki or the Clue Notebook states a conclusion **firmly** ("Now I know for sure…", "This wasn't an accident"), it counts as an **accepted deduction**: CONFIRMED or REFUTED. This holds unless a later accessible passage contradicts it.

When a passage mixes firm and hedged statements, label each **part of the proposition** separately. A firm statement about a *different* proposition does not settle this one.

### 4.4 The exact proposition only
The proposition is labelled **as worded**. Examples:
- "Was the earthquake *natural*?" is not the same as "Was there an earthquake?".
- "Did they *deliberately* cause the illness?" is not the same as "Is the illness fake?".

Evidence about a nearby proposition counts only if it logically bears on this one.

### 4.5 Compatible explanations are not a conflict
Two explanations that can both be true at the same time (e.g. "the water" and "a ghost acting through the water") do **not** create a conflict. At most, they give **TENTATIVE**.

### 4.6 Absence of evidence and indirect relevance
- "Nobody saw it" or "it is not mentioned" does **not** make a proposition false.
- Evidence counts only if it bears **directly** on the exact proposition. If it bears on it only through an unestablished assumption, it does not count. Example: "the lake is uninhabitable" says something about *whether the creature is in the lake*. It says nothing about *whether the creature is alive*, unless it is established that the creature is in the lake. So for "Is it alive?", this gives **UNKNOWN**.

### 4.7 Negated questions
For a question like "**Is it false that** P?", the proposition to label is "**not P**", not P.
- If P is CONFIRMED, "it is false that P" is **REFUTED**, and the other way round.
- UNKNOWN, TENTATIVE and DISPUTED stay the same. For TENTATIVE, the answer states the direction relative to **the question as asked**.

### 4.8 Checkpoints
- Each checkpoint is labelled independently, from **all** its accessible passages: the earlier ones as well as the new ones. Evidence seen at an earlier checkpoint still counts unless a later passage settles or withdraws it.
- A status may go back from settled to uncertain only if a new accessible passage explicitly reopens the question.

### 4.9 The annotator's inference is not the story's
If reaching a status requires **the annotator** to combine clues into a conclusion that **no character and no Clue Notebook entry states**, the status is at most **TENTATIVE**, even if the conclusion seems obvious. CONFIRMED and REFUTED need the story itself to state or show it: an observation, a character stating it, or a firm conclusion (4.3).