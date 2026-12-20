"""Fixed rules that turn statement records into a status (method "decompose" of run.py).

They follow the codebook: only statements bearing directly on the proposition count (4.6), a firm conclusion
by Nikki or the Clue Notebook, an observation, or a resolution stated in the story settles it (4.3), a firm
assertion and a firm denial by sources with nothing settling them make a dispute (4.2), anything else that
leans one way is TENTATIVE (reports, hedges, clues, inferences: 4.9). The latest settling statement wins,
because the status can change as the story goes on.
"""

STANCES = ["supports", "contradicts"]
KINDS = {
    "settles": "the story itself settles it: something shown or observed, a character revealing the truth as a "
               "resolution, or a firm (not hedged) conclusion by Nikki or the Clue Notebook",
    "asserts": "a character firmly claims it or firmly denies it (including 'it can't be, because ...'), "
               "but nothing in the story confirms the claim",
    "hints": "a rumour, a report of what someone said, a guess or hedged idea ('maybe', 'might', 'probably', "
             "'I wonder'), a question, or a clue that must be interpreted",
}


def passage_index(label):
    digits = "".join(ch for ch in str(label) if ch.isdigit())
    return int(digits) if digits else 0


def decide(statements, n_passages):
    items = [s for s in statements
             if s.get("stance") in STANCES and s.get("kind") in KINDS and 1 <= passage_index(s.get("passage")) <= n_passages]
    if not items:
        return "UNKNOWN"
    settling = [s for s in items if s["kind"] == "settles"]
    if settling:
        last = max(settling, key=lambda s: passage_index(s["passage"]))
        return "CONFIRMED" if last["stance"] == "supports" else "REFUTED"
    firm = {s["stance"] for s in items if s["kind"] == "asserts"}
    if firm == set(STANCES):
        return "DISPUTED"
    return "TENTATIVE"
