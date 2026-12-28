"""The offensive-language guard in front of Ask Kitsune.

One denylist, one compiled pattern, one function the assistant calls before it
does anything else. If the question contains a blocked word the request is
answered with a fixed line and the language model is never touched: no tokens
spent, no provider state changed, nothing logged as a model error.

Two things this file is deliberately careful about:

  * Word boundaries, not substrings. `ass` must not fire inside "Assassination
    Classroom", and `chut` must not fire inside "chutiya" (which is its own
    entry, so the longer spelling still matches).
  * Real titles that contain a blocked word. "Bastard!! Heavy Metal, Dark
    Fantasy" is a genuine AniList title, so the title phrases are removed from
    the question before the scan. Someone typing the title gets an answer;
    someone typing the insult still gets the refusal.

Extending it: add a spelling to OFFENSIVE_TERMS, or a title to TITLE_PHRASES.
Nothing else in the codebase needs to change.
"""
from __future__ import annotations

import re

# The one line a refused request returns. Kept here so the copy has a single
# home; the API returns it verbatim and the chat renders it as a normal reply.
REFUSAL_TEXT = (
    "I couldn't complete that request because it contained offensive language. "
    "Remove those words and try again."
)

# Romanized Hindi / Hinglish first, then English, then the slurs. Spellings
# matter more than coverage here: people write these phonetically, so the common
# variants are listed rather than trying to match every possible spelling.
OFFENSIVE_TERMS: tuple[str, ...] = (
    # --- Hinglish gaali -----------------------------------------------------
    "bhadve", "bhadwa", "bhadwe", "bhadva", "bhadvi", "bhadvo",
    "madarchod", "madar chod", "madarchood", "madrchod",
    "mc", "bkl",
    "behenchod", "behanchod", "bhenchod", "bhen chod", "bc",
    "chutiya", "chutya", "chutiye", "chutiyapa", "chutiyaa", "chutiyap",
    "gandu", "gaandu", "gand", "gaand",
    "randi", "rand", "raand", "randwa",
    "harami", "haramkhor", "haramzada", "haramzaada", "haramzade",
    "saala", "saale", "saali", "sala", "sali",
    "kamina", "kamine", "kaminay", "kameena",
    "chod", "chodu", "choda", "chudai", "chudail",
    "lund", "lauda", "loda", "lodu", "laude",
    "bhosdi", "bhosdike", "bhosda", "bhosdiwala", "bhosdika",
    "chut", "chutmarani", "chutmarike",
    "kutiya", "kutta", "kutte", "kutti", "kutton",
    "jhatu", "tatti", "tatte",
    # --- English profanity --------------------------------------------------
    "fuck", "fucks", "fucked", "fucking", "fuckin", "fucker", "fuckers",
    "motherfucker", "motherfuckers", "mf",
    "shit", "shits", "shitty", "shitting", "bullshit", "shithead",
    "bitch", "bitches", "bitchy",
    "bastard", "bastards",
    "ass", "asses", "asshole", "assholes", "arsehole", "arse",
    "dick", "dicks", "dickhead", "cock", "cocks", "cunt", "cunts",
    "pussy", "whore", "whores", "slut", "sluts",
    "prick", "twat", "wanker", "bollocks",
    # --- slurs --------------------------------------------------------------
    "fag", "fags", "faggot", "faggots",
    "nigger", "niggers", "nigga", "niggas",
    "retard", "retards", "retarded",
    "tranny", "chink", "spic", "kike", "paki",
)

# Titles that legitimately contain a blocked word. Removed from the question
# before the scan, longest first, so "Bastard!! Heavy Metal, Dark Fantasy" is
# answered rather than refused.
TITLE_PHRASES: tuple[str, ...] = (
    "bastard!! heavy metal, dark fantasy",
    "bastard!! heavy metal dark fantasy",
    "bastard heavy metal, dark fantasy",
    "bastard heavy metal dark fantasy",
    "bastard!!",
    "bastard !!",
    "heavy metal, dark fantasy",
    "heavy metal dark fantasy",
    "assassination classroom",
)


def _build_pattern(terms: tuple[str, ...]) -> re.Pattern[str]:
    """One alternation, longest term first so the longest spelling wins."""
    parts = []
    for term in sorted(terms, key=len, reverse=True):
        escaped = re.escape(term).replace(r"\ ", r"\s+")
        parts.append(escaped)
    # (?<!...) / (?!...) instead of \b: same effect for words, and it still
    # works for the multi-word entries above.
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(parts) + r")(?![a-z0-9])", re.IGNORECASE)


_PATTERN = _build_pattern(OFFENSIVE_TERMS)


def normalise(text: str) -> str:
    """Lowercase and collapse whitespace, so spacing cannot dodge the scan."""
    return " ".join((text or "").lower().split())


def strip_titles(text: str) -> str:
    """Blank out the title phrases before scanning (see TITLE_PHRASES)."""
    cleaned = normalise(text)
    for phrase in sorted(TITLE_PHRASES, key=len, reverse=True):
        cleaned = cleaned.replace(phrase, " ")
    return cleaned


def find_offensive(text: str) -> str | None:
    """The blocked word in `text`, or None. The word itself is only used for
    tests and for a caller that wants to know why; it is never logged or shown.
    """
    match = _PATTERN.search(strip_titles(text))
    return match.group(0) if match else None


def is_offensive(text: str) -> bool:
    return find_offensive(text) is not None


def refusal(remaining: int = 0) -> dict:
    """The answer payload for a refused request.

    Same shape as every other answer so the chat renders it like any reply:
    one intro line, no picks, no note, no error state.
    """
    return {
        "mode": "refused",
        "provider": None,
        "model": None,
        "source": "guard",
        "intro": REFUSAL_TEXT,
        "overview": "",
        "clarify": None,
        "understood": "",
        "widened": False,
        "applied": "",
        "picks": [],
        "note": None,
        "remaining": remaining,
        "refused": True,
    }
