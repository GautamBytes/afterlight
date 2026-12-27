"""Explain note routing locally. The release policy is owned by note_gate."""

import re
from note_gate import classify
from semantics import rank

# A semantic hint can narrow a question, but cannot clear a hold.
INTENTS = {
    "timing": (
        "Wait for confirmation before sending the album.",
        "Can we send this later, after the weekend?",
    ),
    "revision": (
        "Could we pick a different version of this photograph?",
        "Please adjust the brightness or crop on this image.",
    ),
    "inspection": (
        "Please check this photograph first.",
        "Can you double check this page for me?",
    ),
}
EXAMPLES = [
    {"title": sentence, "intent": group}
    for group, sentences in INTENTS.items()
    for sentence in sentences
]


def similarities(note, entries):
    try:
        return rank(note, entries)
    except ImportError:
        return []


def _frame(note, record, scores):
    refs = re.findall(r"\b(?:page|frame)\s+(\d+)\b", note, re.I)
    if refs:
        n = int(refs[0]) if len(refs[0]) < 6 else 0
        return (
            f"Page {n} requested."
            if 1 <= n <= len(record)
            else "Check the page number."
        )
    if scores and scores[0][1] >= 0.28:
        return f"MiniLM suggests page {scores[0][0] + 1} from its caption."
    terms = set(re.findall(r"[a-z]{4,}", note.lower()))
    for index, slot in enumerate(record, 1):
        if terms.intersection(re.findall(r"[a-z]{4,}", slot["title"].lower())):
            return f"Page {index} matches a title word."
    return "No clear page match."


def explain(note, record, *, scores=None, reviewed=False):
    policy = classify(note)
    if not note.strip():
        return "No client instructions. Verify every page."
    if scores is None:
        scores = similarities(note, record)
    frame = _frame(note, record, scores)
    if policy == "clear":
        return f"Inspection request. {frame} All pages still need verification."
    hypotheses = similarities(note, EXAMPLES)
    intent = None
    if hypotheses:
        i, best = hypotheses[0]
        group = EXAMPLES[i]["intent"]
        runner = max(
            (score for j, score in hypotheses if EXAMPLES[j]["intent"] != group),
            default=0,
        )
        if best >= 0.32 and best - runner >= 0.045:
            intent = group
    if policy == "hold":
        return f"Hold or revision wording. {frame} Confirm clearance or request an updated approval."
    if reviewed:
        return f"Operator acknowledged this exact note. {frame} Verify the approved version."
    hint = {
        "timing": "Possible timing condition. Confirm when the client wants delivery.",
        "revision": "Possible edit request. Confirm which version the client wants.",
        "inspection": "Possible inspection request. Confirm no edits or delays are required.",
        None: "Clarify the client's intent before acknowledging.",
    }[intent]
    return f"Beyond a standard check. {frame} {hint}"
