"""Client release policy. Only explicit inspection requests pass automatically."""

import re
import unicodedata
from typing import Literal

Disposition = Literal["clear", "hold", "review"]
_BLOCK = re.compile(
    r"\b(?:hold|stop|pause|wait|delay|postpone|cancel|withhold|pending|until|"
    r"never|no|not|don't|dont|cannot|can't|cant|avoid|before sending|"
    r"replace|remove|omit|exclude|swap|substitute|delete|retouch|recrop|"
    r"edit out|crop|change|revise|instead|brighter|darker|different|rework|"
    r"reject|rejected|unapproved|withdraw|revoke)\b"
)
_TARGET = (
    r"(?:the )?(?:last edit of (?:the )?)?"
    r"(?:couple|portrait|rings?|jewelry|bouquet|flowers?|ceremony|vows|"
    r"reception|cake|dessert|page [1-9][0-9]?|frame [1-9][0-9]?)(?: photo)?"
)
_INSPECT = re.compile(
    rf"(?:please )?(?:check|double[ -]check|inspect|review|verify) "
    rf"{_TARGET}(?: and {_TARGET})?(?: first| before delivery)?(?: please)?[.!]?"
)


def classify(note: str) -> Disposition:
    if not isinstance(note, str):
        raise ValueError("A client note must be text.")
    clean = unicodedata.normalize("NFKC", note).casefold().replace("’", "'")
    clean = " ".join(clean.split())
    if not clean:
        return "clear"
    if _BLOCK.search(clean):
        return "hold"
    if _INSPECT.fullmatch(clean):
        return "clear"
    return "review"
