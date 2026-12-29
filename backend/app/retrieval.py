"""Ask's retrieval: read a question into constraints, search the whole
catalogue, and be honest about what it could not satisfy.

The old path parsed a question into a handful of fields and then handed the
search to AniList, so the answer's picks came from outside the catalogue and a
constraint the parser did not understand was simply ignored. This module is the
opposite: every constraint is named, every pick is a catalogue row, and a
question the catalogue cannot answer comes back as a no-fit instead of a
plausible list.

Nothing here calls a model. It is plain Python over the title rows so the
behaviour can be measured offline, question by question.

Three ideas, in the order they run:
  1. `understand` - the question becomes an `AskQuery`: genres, moods,
     audience, exclusions, length, era, format, runtime, free-to-watch.
  2. `search` - hard filters over the whole catalogue, then a hybrid score
     (word match on title/genres/synopsis plus constraint fit), then a re-rank
     that keeps a violating title out of the picks.
  3. `explain` - which constraint failed, and for a pick, which catalogue
     fields justify it. Those fields are the only thing an answer may cite.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone

from . import embeddings

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

# Moods are not a catalogue field. Each one is a genre signal plus the words a
# synopsis uses when it really is that mood, so "cosy" cannot be satisfied by an
# action show that happens to share a genre.
MOODS: dict[str, tuple[list[str], list[str]]] = {
    "cosy": (["Slice of Life"], ["everyday", "quiet", "gentle", "wholesome", "friendship", "small town", "cafe", "bakery", "cooking", "home"]),
    "relaxing": (["Slice of Life"], ["quiet", "gentle", "everyday", "peaceful", "slow"]),
    "wholesome": (["Slice of Life"], ["wholesome", "warm", "friendship", "family", "gentle", "kind"]),
    "dark": (["Thriller", "Psychological", "Horror"], ["dark", "brutal", "grim", "death", "murder", "violent", "despair"]),
    "gritty": (["Thriller", "Psychological", "Action"], ["crime", "brutal", "gritty", "underworld", "corrupt"]),
    "funny": (["Comedy"], ["comedy", "funny", "hilarious", "gag", "absurd", "joke"]),
    "romantic": (["Romance"], ["love", "romance", "relationship", "feelings"]),
    "epic": (["Action", "Adventure", "Fantasy"], ["war", "battle", "kingdom", "journey", "legend", "army"]),
    "emotional": (["Drama", "Romance"], ["loss", "grief", "tears", "heartbreak", "farewell", "goodbye"]),
    "sad": (["Drama"], ["loss", "grief", "tragedy", "tears", "heartbreak", "death"]),
    "scary": (["Horror", "Thriller"], ["horror", "terror", "haunted", "curse", "monster"]),
    "smart": (["Mystery", "Psychological"], ["puzzle", "deduction", "mystery", "conspiracy", "clever"]),
}

MOOD_WORDS = {
    "cosy": ("cosy", "cozy", "comfort", "comforting", "unwind", "wind down", "chill", "feel good", "feel-good"),
    "relaxing": ("relaxing", "calm", "peaceful", "soothing"),
    "wholesome": ("wholesome", "heartwarming", "sweet", "nice"),
    "dark": ("dark", "gritty", "bleak", "grim"),
    "gritty": ("gritty", "crime", "noir"),
    "funny": ("funny", "laugh", "comedy", "humour", "humor"),
    "romantic": ("romantic", "romance", "love story"),
    "epic": ("epic", "grand", "sweeping"),
    "emotional": ("emotional", "moving", "tearjerker"),
    "sad": ("sad", "cry", "crying", "tragic", "depressing"),
    "scary": ("scary", "horror", "creepy", "terrifying"),
    "smart": ("smart", "clever", "mind bending", "mind-bending", "psychological"),
}

GENRE_WORDS = {
    "action": "Action", "adventure": "Adventure", "comedy": "Comedy", "drama": "Drama",
    "fantasy": "Fantasy", "mystery": "Mystery", "romance": "Romance", "sci-fi": "Sci-Fi",
    "science fiction": "Sci-Fi", "scifi": "Sci-Fi", "slice of life": "Slice of Life",
    "sports": "Sports", "supernatural": "Supernatural", "thriller": "Thriller",
    "horror": "Horror", "music": "Music", "mecha": "Mecha", "psychological": "Psychological",
    "school": "School", "historical": "Historical", "military": "Military", "space": "Space",
    "magic": "Magic", "demons": "Demons", "time travel": "Time Travel",
}

# Words that name a thing the catalogue does not store. Asking for them is fine;
# the answer has to say the field is missing rather than pretend to check it.
UNSTORED_FIELDS = {
    "audience": ("shounen", "shonen", "seinen", "shoujo", "shojo", "josei", "kids", "family friendly"),
    "studio": ("studio", "from ufotable", "made by", "produced by"),
}

# "not a fighter" is a genre exclusion first: the word "fight" appears in half
# the synopses in the catalogue, so matching on it alone would empty the pool.
EXCLUSION_GENRES = {
    "harem": ["Harem"],
    "isekai": ["Isekai"],
    "mecha": ["Mecha"],
    "fighter": ["Action"],
    "horror": ["Horror"],
    "romance": ["Romance"],
}

# What a person says, kept apart from what a synopsis says: "not a fighter"
# means the genre, while the word "fight" in a synopsis means nothing on its own.
EXCLUSION_TRIGGERS = {
    "harem": ("harem", "harem anime"),
    "isekai": ("isekai", "another world", "reincarnated", "reincarnation"),
    "mecha": ("mecha", "mechs", "giant robot"),
    "fighter": ("fighter", "fighting", "battle shounen", "battle shonen", "brawler", "martial arts"),
    "horror": ("horror", "scary"),
    "romance": ("romance", "romantic", "love story"),
}

EXCLUSION_WORDS = {
    "harem": ("harem",),
    "isekai": ("isekai", "reincarnated", "another world"),
    "mecha": ("mecha", "giant robot"),
    "fighter": ("martial arts", "brawler", "fighting tournament"),
    "horror": ("horror", "haunted"),
    "romance": ("romance",),
}

FILLER = {
    "a", "an", "the", "some", "something", "anything", "show", "shows", "anime", "series", "that",
    "is", "are", "was", "with", "for", "me", "i", "want", "wanna", "need", "looking", "look", "find",
    "recommend", "recommendation", "recommendations", "please", "good", "great", "best", "and", "or",
    "of", "to", "in", "on", "it", "like", "but", "not", "no", "under", "over", "less", "more", "than",
    "at", "least", "most", "from", "watch", "watching", "should", "could", "can", "you", "my", "we",
    "be", "been", "am", "do", "does", "have", "has", "about", "into", "this", "these", "those", "very",
}


# ---------------------------------------------------------------------------
# Reading the question
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Constraint:
    """One thing the question asked for, and how to test a title against it."""

    name: str
    label: str
    relaxable: bool = True


@dataclass
class AskQuery:
    text: str = ""
    genres: list[str] = field(default_factory=list)
    moods: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    max_episodes: int | None = None
    min_episodes: int | None = None
    year_from: int | None = None
    year_to: int | None = None
    formats: list[str] = field(default_factory=list)
    max_minutes: int | None = None
    free_in_india: bool = False
    like_title: str | None = None
    best_first: bool = False
    wants: list[str] = field(default_factory=list)  # fields asked for but not stored
    terms: list[str] = field(default_factory=list)  # content words for the word match

    def constraints(self) -> list[Constraint]:
        out: list[Constraint] = []
        if self.genres:
            out.append(Constraint("genre", "genre " + "/".join(self.genres)))
        if self.moods:
            out.append(Constraint("mood", "mood " + "/".join(self.moods)))
        if self.exclude:
            out.append(Constraint("exclude", "not " + "/".join(self.exclude), relaxable=False))
        if self.max_episodes is not None:
            out.append(Constraint("max_episodes", f"up to {self.max_episodes} episodes"))
        if self.min_episodes is not None:
            out.append(Constraint("min_episodes", f"at least {self.min_episodes} episodes"))
        if self.year_from or self.year_to:
            out.append(Constraint("year", f"{self.year_from or 'any'}–{self.year_to or 'now'}"))
        if self.formats:
            out.append(Constraint("format", "/".join(f.lower() for f in self.formats)))
        if self.max_minutes:
            out.append(Constraint("runtime", f"under {self.max_minutes} minutes"))
        if self.free_in_india:
            out.append(Constraint("free", "free to watch in India"))
        return out

    def describe(self) -> str:
        return ", ".join(c.label for c in self.constraints()) or "no hard filters"


_NUMBER_WORDS = {
    "twelve": 12, "thirteen": 13, "twenty": 20, "twenty-four": 24, "twenty four": 24,
    "twenty-five": 25, "twenty five": 25, "thirty": 30, "fifty": 50, "hundred": 100,
}


def _number(token: str) -> int | None:
    token = token.strip()
    if token.isdigit():
        return int(token)
    return _NUMBER_WORDS.get(token)


def _content_terms(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9\-']+", text.lower())
    out = []
    for word in words:
        if len(word) < 3 or word in FILLER or word.isdigit():
            continue
        if word not in out:
            out.append(word)
    return out


def understand(question: str, previous: AskQuery | None = None) -> AskQuery:
    """Read the question into constraints.

    A follow-up keeps what the conversation already settled: "make it shorter"
    after "a cosy comedy" still means a cosy comedy. Only a field the new text
    actually speaks about is replaced, and "instead"/"actually" clears the mood
    and genre reads so a change of direction is not dragged back.
    """
    text = " " + " ".join(question.lower().split()) + " "
    q = replace(previous) if previous is not None else AskQuery()
    q.text = question

    if re.search(r"\b(instead|actually|rather|never mind|forget that|different)\b", text):
        q = AskQuery(text=question)

    for phrase, genre in GENRE_WORDS.items():
        if re.search(rf"\b{re.escape(phrase)}\b", text) and genre not in q.genres:
            q.genres.append(genre)

    for mood, words in MOOD_WORDS.items():
        if any(w in text for w in words) and mood not in q.moods:
            q.moods.append(mood)

    for name, words in UNSTORED_FIELDS.items():
        if any(w in text for w in words) and name not in q.wants:
            q.wants.append(name)

    # "not a fighter", "no harem", "anything but horror"
    for name, words in EXCLUSION_TRIGGERS.items():
        for word in words:
            if re.search(rf"\b(no|not|without|except|anything but|other than)\b[^.]{{0,20}}\b{re.escape(word)}", text):
                if name not in q.exclude:
                    q.exclude.append(name)
                break

    upper = re.search(
        r"(under|less than|fewer than|max|maximum|at most|shorter than)\s+([a-z0-9\-]+)\s*(ep|eps|episode|episodes)?",
        text,
    )
    if upper:
        value = _number(upper.group(2))
        if value:
            q.max_episodes = value if upper.group(1) in {"max", "maximum", "at most"} else value - 1
            q.min_episodes = None

    lower = re.search(
        r"(over|more than|longer than|at least|min|minimum)\s+([a-z0-9\-]+)\s*(ep|eps|episode|episodes)?",
        text,
    )
    if lower:
        value = _number(lower.group(2))
        if value:
            q.min_episodes = value if lower.group(1) in {"at least", "min", "minimum"} else value + 1
            q.max_episodes = None

    if re.search(r"\bshort(er)?\b|\bquick\b|\bone sitting\b|\bnot too long\b", text) and q.max_episodes is None:
        q.max_episodes = 13
    if re.search(r"\blong(er)?\b|\bnever ends\b|\blong running\b|\blong-running\b", text) and q.min_episodes is None:
        q.min_episodes = 50

    # A film under two hours is a runtime ask, not an episode ask.
    hours = re.search(r"under\s+(\d+(?:\.\d+)?)\s*(hour|hours|hr|hrs|h)\b", text)
    if hours:
        q.max_minutes = int(float(hours.group(1)) * 60)
        q.max_episodes = None
    elif re.search(r"\b(movie|movies|film|films)\b", text) and "MOVIE" not in q.formats:
        q.formats = ["MOVIE"]

    if re.search(r"\b(movie|movies|film|films)\b", text) and "MOVIE" not in q.formats:
        q.formats = ["MOVIE"]
    elif re.search(r"\b(series|show|shows|tv)\b", text) and q.formats != ["MOVIE"]:
        q.formats = ["TV"]

    this_year = datetime.now(timezone.utc).year
    decade = re.search(r"\b((?:19|20)\d0)s\b", text)
    short_decade = re.search(r"\b(\d0)s\b", text)
    single_year = re.search(r"\b((?:19|20)\d{2})\b", text)
    if decade:
        start = int(decade.group(1))
        q.year_from, q.year_to = start, start + 9
    elif short_decade:
        value = int(short_decade.group(1))
        start = 1900 + value if value >= 50 else 2000 + value
        q.year_from, q.year_to = start, start + 9
    elif single_year:
        year = int(single_year.group(1))
        q.year_from, q.year_to = year, year
    elif re.search(r"\b(recent|newest|latest|this season|airing|new)\b", text):
        q.year_from = this_year - 2
        q.year_to = None
    elif re.search(r"\b(classic|older|old school|old-school|retro)\b", text):
        q.year_from = None
        q.year_to = 2012

    if re.search(r"\b(free|no subscription|without paying|without a subscription|ad-supported)\b", text):
        q.free_in_india = True

    if re.search(r"\b(best|top|highest rated|greatest|masterpiece|highly rated|acclaimed)\b", text):
        q.best_first = True

    if re.search(r"\b(like|similar to|reminds me of|jaisa|jaisi)\b", text):
        # The named title is resolved by the caller, which has the catalogue.
        named = re.search(r"(?:like|similar to|reminds me of)\s+([a-z0-9 :'\-]{3,60})", text)
        if named:
            q.like_title = named.group(1).strip()

    q.terms = _content_terms(question)
    return q


# ---------------------------------------------------------------------------
# Reading a title
# ---------------------------------------------------------------------------


def _get(row, name, default=None):
    if isinstance(row, dict):
        return row.get(name, default)
    return getattr(row, name, default)


def _synopsis(row) -> str:
    return (_get(row, "synopsis") or "").lower()


def _genres(row) -> list[str]:
    return list(_get(row, "genres") or [])


def _minutes(row) -> int | None:
    value = _get(row, "duration_minutes") or _get(row, "runtime_minutes")
    return int(value) if value else None


def _meets(row, q: AskQuery, name: str) -> bool:
    """Does this title satisfy one named constraint?"""
    if name == "genre":
        return bool(set(_genres(row)) & set(q.genres))
    if name == "mood":
        for mood in q.moods:
            genres, words = MOODS.get(mood, ([], []))
            if set(_genres(row)) & set(genres):
                return True
            text = _synopsis(row)
            if any(word in text for word in words):
                return True
        return False
    if name == "exclude":
        text = _synopsis(row)
        genres = {g.lower() for g in _genres(row)}
        for name_ in q.exclude:
            if genres & {g.lower() for g in EXCLUSION_GENRES.get(name_, [])}:
                return False
            if any(word in text for word in EXCLUSION_WORDS.get(name_, ())):
                return False
        return True
    if name == "max_episodes":
        if _get(row, "format") == "MOVIE":
            return True
        episodes = _get(row, "episodes")
        # An episode count the catalogue does not store cannot be promised to
        # be short.
        return episodes is not None and episodes <= q.max_episodes
    if name == "min_episodes":
        episodes = _get(row, "episodes")
        return episodes is not None and episodes >= q.min_episodes
    if name == "year":
        year = _get(row, "year")
        if year is None:
            return False
        if q.year_from and year < q.year_from:
            return False
        if q.year_to and year > q.year_to:
            return False
        return True
    if name == "format":
        return (_get(row, "format") or "") in q.formats
    if name == "runtime":
        minutes = _minutes(row)
        # A runtime the catalogue does not store cannot be promised.
        return minutes is not None and minutes <= q.max_minutes
    if name == "free":
        return bool(_get(row, "free"))
    return True


def violations(row, q: AskQuery) -> list[str]:
    return [c.name for c in q.constraints() if not _meets(row, q, c.name)]


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


@dataclass
class Retrieval:
    picks: list = field(default_factory=list)
    relaxed: list[str] = field(default_factory=list)
    unmet: list[str] = field(default_factory=list)
    no_fit: bool = False
    considered: int = 0

    @property
    def widened(self) -> bool:
        return bool(self.relaxed)


def _word_score(row, q: AskQuery) -> float:
    """A small BM25 over the fields a person's words can actually match."""
    if not q.terms:
        return 0.0
    title = (_get(row, "title") or "").lower()
    genres = " ".join(_genres(row)).lower()
    synopsis = _synopsis(row)
    moods_text = " ".join(" ".join(MOODS.get(m, ([], []))[1]) for m in q.moods)
    score = 0.0
    for term in q.terms:
        if term in title:
            score += 3.0
        if term in genres:
            score += 2.0
        if term in moods_text:
            score += 0.5
        hits = synopsis.count(term)
        if hits:
            score += min(1.5, 0.5 + math.log(1 + hits))
    return score


def _quality(row) -> float:
    score = _get(row, "score") or 0.0
    rating = _get(row, "rating_avg") or 0.0
    count = _get(row, "rating_count") or 0
    return float(score) + 0.2 * float(rating) + min(0.5, count / 40.0)


def search(
    rows,
    q: AskQuery,
    limit: int = 5,
    vectors: dict | None = None,
    query_vector: list[float] | None = None,
) -> Retrieval:
    """Filter the whole catalogue, score what is left, and never fake a match.

    The exclusions are never dropped: a person who said "not a fighter" would
    rather see fewer picks than an action show. Everything else is relaxed one
    constraint at a time, and whatever was dropped is reported so the answer can
    name it.
    """
    constraints = q.constraints()
    result = Retrieval(considered=len(rows))

    def semantic(row) -> float:
        if not query_vector or not vectors:
            return 0.0
        vector = vectors.get(_get(row, "id"))
        return embeddings.cosine(query_vector, vector) if vector else 0.0

    if not constraints:
        # No rules to obey: meaning decides, with quality as the tie-break.
        ranked = sorted(rows, key=lambda r: (-semantic(r), -_word_score(r, q), -_quality(r)))
        result.picks = ranked[:limit]
        return result

    # Which constraints the catalogue cannot satisfy at all? Report them, then
    # relax them in the order a person would give them up.
    order = ["free", "year", "max_episodes", "min_episodes", "format", "runtime", "mood", "genre"]
    unmet: list[str] = []
    active = {c.name: c for c in constraints}

    def matching(active_names: set[str]) -> list:
        return [row for row in rows if all(_meets(row, q, name) for name in active_names)]

    active_names = set(active)
    pool = matching(active_names)

    for name in order:
        if len(pool) >= max(limit, 3):
            break
        constraint = active.get(name)
        if constraint is None or not constraint.relaxable or name not in active_names:
            continue
        active_names.discard(name)
        if not matching({name}):
            unmet.append(constraint.label)
        result.relaxed.append(constraint.label)
        pool = matching(active_names)

    if not pool:
        result.no_fit = True
        result.unmet = unmet
        return result

    def mood_hits(row) -> int:
        text = _synopsis(row)
        hits = 0
        for mood in q.moods:
            genres, words = MOODS.get(mood, ([], []))
            if any(word in text for word in words):
                hits += 1
            elif set(_genres(row)) & set(genres):
                hits += 1
        return hits

    def rank(row):
        # Constraints are hard and come first: a title that breaks one never
        # outranks a title that keeps them, however close its vector is.
        missing = [name for name in active_names if not _meets(row, q, name)]
        words = _word_score(row, q) + 2.0 * mood_hits(row)
        meaning = semantic(row)
        fit = len(active_names) - len(missing)
        return (-fit, -(words + 3.0 * meaning), -_quality(row))

    pool.sort(key=rank)
    result.picks = pool[:limit]
    result.unmet = unmet
    return result


# ---------------------------------------------------------------------------
# Explaining a pick
# ---------------------------------------------------------------------------

_FIELD_LABELS = (
    ("genres", "genre"),
    ("year", "year"),
    ("episodes", "episodes"),
    ("format", "format"),
    ("score", "score"),
    ("free", "free to watch"),
)


def grounding(row, q: AskQuery | None = None) -> list[str]:
    """The catalogue fields behind a pick, as `label: value` strings.

    An answer may cite these and nothing else. A field the row does not carry is
    left out rather than guessed.
    """
    facts: list[str] = []
    genres = _genres(row)
    if genres:
        facts.append("genre: " + ", ".join(genres))
    if _get(row, "year"):
        facts.append(f"year: {_get(row, 'year')}")
    if _get(row, "episodes"):
        facts.append(f"episodes: {_get(row, 'episodes')}")
    if _get(row, "format"):
        facts.append(f"format: {_get(row, 'format')}")
    if _get(row, "score"):
        facts.append(f"score: {float(_get(row, 'score')):.1f}")
    if _get(row, "free"):
        facts.append("free to watch: yes")
    return facts


def explain(q: AskQuery, result: Retrieval) -> str | None:
    """One honest sentence about what the search could not do, or None."""
    bits: list[str] = []
    if result.unmet:
        bits.append("the catalogue has nothing for " + ", ".join(result.unmet))
    if result.relaxed:
        bits.append("closest matches, not meeting " + ", ".join(result.relaxed))
    for want in q.wants:
        bits.append(f"{want} is not recorded in the catalogue")
    return "; ".join(bits) or None
