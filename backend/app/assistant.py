"""Ask Kitsune: our own catalogue first, a language model second.

The important idea is that the model never invents anime. It only ever sees
titles we already store, it answers with ids, and every title shown to a person
is read back out of the database afterwards. That is what makes this a
retrieval-augmented answer instead of a chatbot that can hallucinate a show.

Five steps, in order:

  1. understand  turn the question into filters: genre, episode count, year,
                 format, "free only", and "like <title>"
  2. retrieve    one SQL query over `titles` gives at most 24 candidates
  3. ask         send only those candidates to Groq's free API, ask for JSON
  4. check       drop any id the model made up; a pick must be a candidate
  5. cache       an identical question is answered from the table, at no cost

If the provider is unavailable, the daily ceiling is reached, or the reply does
not parse, step 4 still runs and the caller gets plain catalogue results. The
page never breaks; it just says the assistant is resting.
"""
from __future__ import annotations

import hashlib
import asyncio
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .models import AssistantQuery, Title, WatchOffer

FREE_TYPES = ("FREE", "ADS")

# Words people actually type, mapped onto the genres our catalogue stores.
# Keeping this a plain dict is deliberate: no model call, no fuzzy matching, and
# a beginner can add a word without reading any other file.
GENRE_WORDS: dict[str, str] = {
    "action": "Action",
    "fight": "Action",
    "fighting": "Action",
    "battle": "Action",
    "adventure": "Adventure",
    "journey": "Adventure",
    "comedy": "Comedy",
    "funny": "Comedy",
    "hilarious": "Comedy",
    "humour": "Comedy",
    "humor": "Comedy",
    "drama": "Drama",
    "emotional": "Drama",
    "sad": "Drama",
    "cry": "Drama",
    "fantasy": "Fantasy",
    "magic": "Fantasy",
    "isekai": "Fantasy",
    "mystery": "Mystery",
    "detective": "Mystery",
    "romance": "Romance",
    "romantic": "Romance",
    "love": "Romance",
    "sci-fi": "Sci-Fi",
    "scifi": "Sci-Fi",
    "science fiction": "Sci-Fi",
    "space": "Sci-Fi",
    "cyberpunk": "Sci-Fi",
    "psychological": "Psychological",
    "mind-bending": "Psychological",
    "dark": "Psychological",
    "dark ": "Thriller",
    "slice of life": "Slice of Life",
    "slice-of-life": "Slice of Life",
    "wholesome": "Slice of Life",
    "cozy": "Slice of Life",
    "relaxing": "Slice of Life",
    "horror": "Horror",
    "scary": "Horror",
    "thriller": "Thriller",
    "tense": "Thriller",
    "suspense": "Thriller",
    "sports": "Sports",
    "sport": "Sports",
    "mecha": "Mecha",
    "robot": "Mecha",
    "music": "Music",
    "band": "Music",
    "supernatural": "Supernatural",
    "ghost": "Supernatural",
    "demon": "Supernatural",
    "youkai": "Supernatural",
}

# "Something like X" is the most common way people ask for a recommendation, and
# in India half of them write it in Hinglish. Any of these words means "find the
# title I just named and recommend things like it".
SIMILAR_WORDS = (
    "like", "similar to", "same as", "type ka", "type ki", "type of",
    "jaisa", "jaisi", "jaise", "jaisa kuch", "jaisi koi", "waisa", "waisi",
)

SHORT_WORDS = ("short", "quick", "one sitting", "binge in a day", "not too long")
LONG_WORDS = ("long", "hundreds of episodes", "never ends", "long running", "long-running")

NUMBER_WORDS = {
    "twelve": 12, "thirteen": 13, "twenty": 20, "twenty-four": 24, "twenty five": 25,
    "twenty-five": 25, "thirty": 30, "fifty": 50, "hundred": 100,
}


@dataclass
class Filters:
    """What we understood from the question. Every field is optional."""

    genres: list[str] = field(default_factory=list)
    max_episodes: int | None = None
    min_episodes: int | None = None
    year_from: int | None = None
    year_to: int | None = None
    format: str | None = None
    free_only: bool = False
    best_first: bool = False
    like_title: str | None = None
    similar_hint: bool = False

    def describe(self) -> str:
        """Human-readable summary, shown in the API response and the README."""
        bits: list[str] = []
        if self.genres:
            bits.append("genre " + "/".join(self.genres))
        if self.max_episodes:
            bits.append(f"up to {self.max_episodes} episodes")
        if self.min_episodes:
            bits.append(f"at least {self.min_episodes} episodes")
        if self.year_from or self.year_to:
            bits.append(f"{self.year_from or 'any'}–{self.year_to or 'now'}")
        if self.format:
            bits.append(self.format.lower())
        if self.free_only:
            bits.append("free to watch")
        if self.like_title:
            bits.append(f"similar to {self.like_title}")
        return ", ".join(bits) or "no hard filters"


@dataclass(frozen=True)
class Provider:
    """One OpenAI-compatible endpoint we are allowed to spend free quota on.

    `daily_limit` belongs to the provider, not to the app: OpenRouter's free
    allowance is 50 requests a day while the account holds no credit, Groq's is
    100. Keeping the number on the provider means switching providers cannot
    silently overspend one of them.
    """

    name: str
    base_url: str
    model: str
    api_key: str
    daily_limit: int
    # How long to wait before giving up on this provider. The free OpenRouter
    # router can sit on a slow model, and a person would rather have Groq's
    # answer in a second than OpenRouter's in twenty-five.
    timeout_seconds: float
    # Extra fields for the chat request. Groq's gpt-oss models think for ten to
    # fifteen seconds before their first visible token unless reasoning is set to
    # "low"; measured, that is the difference between 0.4s and 15s.
    request_extras: dict
    extra_headers: dict[str, str]


def provider_chain() -> list[Provider]:
    """The providers to try, in order, for this deployment.

    ASSISTANT_PROVIDER names the one that leads ("groq" or "openrouter"); the
    other follows as the fallback. Measured on the free tiers: Groq answers in
    about 0.3 seconds, OpenRouter's free models have been returning 429s and
    empty replies, so Groq leads and OpenRouter still gets its turn.
    """
    groq_key = settings.groq_api_key.strip()
    openrouter_key = settings.openrouter_api_key.strip()

    groq = Provider(
        name="Groq",
        base_url=settings.groq_base_url,
        model=settings.groq_model,
        api_key=groq_key,
        # Groq's free tier is 100 requests a day at 10 a minute.
        daily_limit=min(settings.assistant_daily_limit * 2, 80),
        timeout_seconds=10.0,
        request_extras={"reasoning_effort": "low"},
        extra_headers={},
    )
    openrouter = Provider(
        name="OpenRouter",
        base_url=settings.openrouter_base_url,
        model=settings.assistant_model,
        api_key=openrouter_key,
        # 40 of the free 50 a day, leaving room for a manual test.
        daily_limit=min(settings.assistant_daily_limit, 40),
        timeout_seconds=10.0,
        request_extras={},
        extra_headers={
            # OpenRouter asks for these to identify the app; they are not
            # secrets and they make the usage page readable.
            "HTTP-Referer": "https://kitsuneai.onrender.com",
            "X-Title": "Kitsune",
        },
    )

    order = [groq, openrouter] if settings.assistant_provider != "openrouter" else [openrouter, groq]
    return [provider for provider in order if provider.api_key]


def _episode_number(token: str) -> int | None:
    token = token.strip()
    if token.isdigit():
        return int(token)
    return NUMBER_WORDS.get(token)


def parse_question(question: str) -> Filters:
    """Read the question like a person would: look for genre words, episode
    limits, a decade, a format, the word "free", and any title we already know.

    This is plain string matching on purpose. It is cheap, it is predictable, and
    the model gets the final say about which candidates are best anyway.
    """
    text = " " + question.lower().strip() + " "
    filters = Filters()

    for word, genre in GENRE_WORDS.items():
        if word in text and genre not in filters.genres:
            filters.genres.append(genre)

    # "under 25 episodes", "less than 12 eps", "max 24", "at most 13 episodes"
    upper = re.search(
        r"(under|less than|fewer than|max|maximum|at most|shorter than)\s+([a-z0-9\-]+)\s*(ep|eps|episode|episodes)?",
        text,
    )
    if upper:
        value = _episode_number(upper.group(2))
        if value:
            # "under 25" means 24 or fewer; "max 25" means 25.
            filters.max_episodes = value if upper.group(1) in {"max", "maximum", "at most"} else value - 1

    lower = re.search(
        r"(over|more than|longer than|at least|min|minimum)\s+([a-z0-9\-]+)\s*(ep|eps|episode|episodes)?",
        text,
    )
    if lower:
        value = _episode_number(lower.group(2))
        if value:
            filters.min_episodes = value if lower.group(1) in {"at least", "min", "minimum"} else value + 1

    if filters.max_episodes is None and any(word in text for word in SHORT_WORDS):
        filters.max_episodes = 13
    if filters.min_episodes is None and any(word in text for word in LONG_WORDS):
        filters.min_episodes = 50

    this_year = datetime.now(timezone.utc).year

    # "the 2020s" and "the 90s" are both decades. A four-digit decade is read as
    # written; a two-digit one needs a guess, so 50 and up means 19xx.
    decade_start = None
    four_digit_decade = re.search(r"\b((?:19|20)\d0)s\b", text)
    two_digit_decade = re.search(r"\b(\d0)s\b", text)
    if four_digit_decade:
        decade_start = int(four_digit_decade.group(1))
    elif two_digit_decade:
        value = int(two_digit_decade.group(1))
        decade_start = 1900 + value if value >= 50 else 2000 + value

    single_year = re.search(r"\b((?:19|20)\d{2})\b", text)

    if decade_start is not None:
        filters.year_from, filters.year_to = decade_start, decade_start + 9
    elif single_year:
        year = int(single_year.group(1))
        filters.year_from, filters.year_to = year, year
    elif any(word in text for word in ("recent", "new ", "newest", "latest", "this season", "airing")):
        filters.year_from = this_year - 2
    elif any(word in text for word in ("classic", "older", "old school", "old-school", "retro")):
        filters.year_to = 2012

    if re.search(r"\b(movie|movies|film|films)\b", text):
        filters.format = "MOVIE"
    elif re.search(r"\b(series|show|shows|tv)\b", text):
        filters.format = "TV"

    if re.search(r"\b(free|no subscription|without paying|without a subscription|ad-supported)\b", text):
        filters.free_only = True

    if re.search(r"\b(best|top|highest rated|greatest|masterpiece|highly rated|acclaimed)\b", text):
        filters.best_first = True

    if any(word in text for word in SIMILAR_WORDS):
        filters.similar_hint = True

    return filters


async def find_named_title(session: AsyncSession, question: str) -> Title | None:
    """"something like One Piece but shorter" -> the One Piece row.

    People name a show by its short name: "demon slayer jaisa kuch" against a
    catalogue entry called "Demon Slayer: Kimetsu no Yaiba". So we compare the
    part before the colon (and the romaji title) against the question, and the
    longest match wins, which stops "kaisen" beating "jujutsu kaisen".
    """
    text = " ".join(question.lower().split())
    rows = (await session.execute(select(Title.title, Title.title_romaji, Title.slug))).all()

    best_length = 0
    best_slug: str | None = None
    for title, romaji, slug in rows:
        for candidate in (title, romaji):
            if not candidate:
                continue
            short_name = candidate.split(":")[0].strip().lower()
            if len(short_name) > 3 and short_name in text and len(short_name) > best_length:
                best_length = len(short_name)
                best_slug = slug

    if best_slug is None:
        return None
    return (await session.execute(select(Title).where(Title.slug == best_slug))).scalar_one_or_none()


def _candidate_query(filters: Filters, seed: Title | None, limit: int):
    """Build the SQL. One `where` per understood constraint, nothing clever."""
    stmt = select(Title)
    conditions = []

    genres = list(filters.genres)
    if seed and seed.genres:
        genres += [g for g in seed.genres if g not in genres]
    if genres:
        conditions.append(Title.genres.overlap(genres))
    if filters.max_episodes:
        conditions.append(or_(Title.episodes <= filters.max_episodes, Title.format == "MOVIE"))
    if filters.min_episodes:
        conditions.append(Title.episodes >= filters.min_episodes)
    if filters.year_from:
        conditions.append(Title.year >= filters.year_from)
    if filters.year_to:
        conditions.append(Title.year <= filters.year_to)
    if filters.format:
        conditions.append(Title.format == filters.format)
    if filters.free_only:
        conditions.append(
            select(WatchOffer.id)
            .where(
                WatchOffer.title_id == Title.id,
                WatchOffer.region == "IN",
                WatchOffer.monetization.in_(FREE_TYPES),
            )
            .exists()
        )
    if seed is not None:
        conditions.append(Title.id != seed.id)

    if conditions:
        stmt = stmt.where(*conditions)
    if filters.best_first:
        stmt = stmt.order_by(Title.score.desc().nullslast(), Title.popularity.desc().nullslast())
    else:
        stmt = stmt.order_by(Title.popularity.desc().nullslast(), Title.score.desc().nullslast())
    return stmt.limit(limit)


async def retrieve(session: AsyncSession, filters: Filters, limit: int = 16) -> tuple[list[Title], Filters]:
    """Get candidates, widening the question rather than returning nothing.

    A question like "dark thriller movies from the 90s, free, under 12 episodes"
    may match nothing in a 78-title catalogue. So we try the full question first,
    then drop one constraint at a time and *keep* whatever each attempt found.
    The filters that actually produced results come back with the titles, so the
    page can say honestly what it searched for.
    """
    seed = await find_named_title(session, filters.like_title or "") if filters.like_title else None

    without_years = Filters(**{**filters.__dict__})
    without_years.year_from = without_years.year_to = None

    without_length = Filters(**{**without_years.__dict__})
    without_length.max_episodes = without_length.min_episodes = None

    without_genre = Filters(**{**without_length.__dict__})
    without_genre.genres = []
    without_genre.format = None

    collected: dict[int, Title] = {}
    applied = filters
    for attempt in (filters, without_years, without_length, without_genre):
        rows = list((await session.execute(_candidate_query(attempt, seed, limit))).scalars())
        if rows:
            applied = attempt
        for title in rows:
            collected.setdefault(title.id, title)
        # Enough choice for the model (it returns 3 to 5 picks) - stop widening.
        if len(collected) >= 10:
            break
    return list(collected.values())[:limit], applied


def build_messages(question: str, candidates: list[Title]) -> list[dict]:
    """The prompt. Two messages: a fixed instruction, then the real data.

    The candidate block is deliberately compact - id, title, year, episodes,
    format, genres, score and 150 characters of synopsis. Short input keeps us
    inside the free tier's 8,000 tokens per minute, and it also stops the model
    from padding its reasons with details nobody asked for.
    """
    lines = []
    for title in candidates:
        synopsis = (title.synopsis or "").replace("\n", " ")[:120]
        lines.append(
            f"{title.id} | {title.title} | {title.year or '?'} | "
            f"{title.episodes or '?'} eps | {title.format or '?'} | "
            f"{', '.join(title.genres or [])} | score {float(title.score or 0):.1f} | {synopsis}"
        )

    system = (
        "You are Kitsune, a recommendation assistant inside an anime streaming site. "
        "You get a viewer's request and a numbered list of titles from our catalogue. "
        "Choose 6 titles that best fit the request, and never fewer than 5 unless the list really "
        "holds fewer good matches. "
        "Reply with JSON only, no markdown, shaped exactly like: "
        '{"intro": "one sentence, max 30 words", "picks": [{"id": 1, "reason": "max 30 words"}]} '
        "The intro is the one line the viewer reads first: write it the way a friend would text, in the "
        "same language they used (Hinglish for Hinglish, English for English), name what they asked for "
        "and say why these fit. Never start with 'Here are'. Never mention filters, genres lists, "
        "searching, candidates or anything about how you work. "
        "If fewer than 5 titles genuinely fit, say so plainly in the intro instead of padding the list. "
        "Rules for picks: use only ids from the list; never invent a title; each reason must point at "
        "something in that candidate's data (genre, episode count, year, format or synopsis); "
        "no spoilers beyond the given synopsis."
    )
    user = (
        f"Request: {question}\n\n"
        "Candidates (id | title | year | episodes | format | genres | score | synopsis):\n"
        + "\n".join(lines)
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def read_json_reply(text: str) -> dict:
    """Turn whatever the model typed into a dict.

    OpenRouter's free router can pick models that do not support JSON mode, so
    the reply may arrive wrapped in ```json fences or with a sentence before the
    object. We ask for JSON, then take the outermost {...} we can find. Anything
    unparseable raises, and the caller treats that as a failed answer.
    """
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    start_brace, end_brace = cleaned.find("{"), cleaned.rfind("}")
    if start_brace == -1 or end_brace == -1:
        raise ValueError("no JSON object in the reply")
    return json.loads(cleaned[start_brace : end_brace + 1])


async def _post_chat(provider: Provider, payload: dict) -> dict:
    headers = {
        "Authorization": f"Bearer {provider.api_key}",
        "Content-Type": "application/json",
        **provider.extra_headers,
    }
    async with httpx.AsyncClient(timeout=provider.timeout_seconds) as client:
        response = await client.post(
            f"{provider.base_url}/chat/completions", json=payload, headers=headers
        )
    if response.status_code != 200:
        # 429 is the free route saying "not now"; 402 means it wants credit.
        raise RuntimeError(f"{provider.name} returned {response.status_code}")
    return response.json()


async def call_model(provider: Provider, messages: list[dict]) -> tuple[dict, dict]:
    """One call to an OpenAI-compatible chat endpoint.

    Two attempts on purpose. The first asks for JSON mode and short reasoning,
    which is what we want. A free router may hand the request to a model that
    does not support either parameter and reject it, so the second attempt drops
    both and relies on `read_json_reply` to find the JSON in whatever comes back.
    Returns (parsed_json, usage); raises if both attempts fail.
    """
    base = {
        "model": provider.model,
        "messages": messages,
        "temperature": 0.4,
        "max_completion_tokens": 700,
    }
    strict = {
        **base,
        "response_format": {"type": "json_object"},
        "reasoning_effort": "low",
    }
    try:
        body = await _post_chat(provider, strict)
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, list):  # some providers return content parts
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return read_json_reply(content), body.get("usage", {})
    except Exception as first_error:
        body = await _post_chat(provider, base)
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        try:
            return read_json_reply(content), body.get("usage", {})
        except Exception:
            raise first_error


def _hash(question: str) -> str:
    normalised = " ".join(question.lower().split())
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()


async def model_calls_today(session: AsyncSession, provider_name: str) -> int:
    """How much of one provider's free daily quota we have spent today."""
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(
        (
            await session.execute(
                select(func.count(AssistantQuery.id)).where(
                    AssistantQuery.source == "model",
                    AssistantQuery.provider == provider_name,
                    AssistantQuery.created_at >= start,
                )
            )
        ).scalar_one()
    )


async def cached_answer(session: AsyncSession, question: str) -> AssistantQuery | None:
    """A stored answer for the same question, if it is still fresh."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.assistant_cache_days)
    return (
        await session.execute(
            select(AssistantQuery).where(
                AssistantQuery.query_hash == _hash(question), AssistantQuery.created_at >= cutoff
            )
        )
    ).scalar_one_or_none()


def _pick_payload(title: Title, reason: str, is_free: bool) -> dict:
    return {
        "id": title.id,
        "slug": title.slug,
        "title": title.title,
        "poster": f"/media/{title.poster}" if title.poster else None,
        "year": title.year,
        "episodes": title.episodes,
        "format": title.format,
        "score": float(title.score) if title.score is not None else None,
        "genres": list(title.genres or []),
        "free": is_free,
        "reason": reason,
    }


async def _free_ids(session: AsyncSession, ids: list[int]) -> set[int]:
    if not ids:
        return set()
    rows = await session.execute(
        select(WatchOffer.title_id).where(
            WatchOffer.title_id.in_(ids),
            WatchOffer.region == "IN",
            WatchOffer.monetization.in_(FREE_TYPES),
        )
    )
    return {row[0] for row in rows.all()}


async def ask(session: AsyncSession, question: str) -> dict:
    """The whole flow, end to end. The router only checks the request shape.

    Order of events: cache -> retrieve -> try each provider that still has free
    quota today -> check the reply against the catalogue -> store the answer.
    Every exit that is not a model answer still returns real titles.
    """
    question = " ".join(question.split())[:200]
    started = time.monotonic()
    chain = provider_chain()

    cached = await cached_answer(session, question)
    if cached is not None:
        remaining = await _remaining_for(session, chain)
        return {**cached.answer, "mode": "cache", "remaining": remaining}

    filters = parse_question(question)
    named = await find_named_title(session, question)
    if named is not None:
        filters.like_title = named.title
    candidates, applied = await retrieve(session, filters)
    widened = applied is not filters
    free = await _free_ids(session, [t.id for t in candidates])
    remaining = await _remaining_for(session, chain)

    # --- Fallback: no key, every quota gone, or every provider refused ------
    def fallback(note: str) -> dict:
        return {
            "mode": "fallback",
            "provider": None,
            "model": None,
            "intro": "The assistant is resting right now - these are the closest matches in the catalogue.",
            "understood": filters.describe(),
            "widened": widened,
            "applied": applied.describe(),
            "picks": [_pick_payload(t, "", t.id in free) for t in candidates[:5]],
            "note": note + (" Nothing matched every part of that, so these are the closest." if widened else ""),
            "remaining": remaining,
        }

    if not chain:
        return fallback("No AI key is configured on this server.")
    if remaining <= 0:
        return fallback("Today's free AI allowance is used up. Browse the catalogue as usual; it resets at midnight UTC.")

    # --- The model turn: first provider that answers wins -------------------
    by_id = {t.id: t for t in candidates}
    messages = build_messages(question, candidates)
    failure: str | None = None
    for provider in chain:
        used_today = await model_calls_today(session, provider.name)
        if used_today >= provider.daily_limit:
            failure = f"{provider.name}'s free daily allowance is used up."
            continue
        try:
            answer, usage = await call_model(provider, messages)
        except Exception as exc:  # refused, timed out, or unparseable
            failure = f"{provider.name} did not answer ({type(exc).__name__})."
            continue

        picks = []
        for item in (answer.get("picks") or [])[:6]:
            title = by_id.get(item.get("id"))
            if title is None:  # the model invented an id - drop it, never show it
                continue
            # Some models type a non-breaking hyphen; keep the text plain ASCII.
            reason = str(item.get("reason") or "").replace("\u2011", "-").strip()[:240]
            picks.append(_pick_payload(title, reason, title.id in free))

        if not picks:  # a reply with no usable ids is a failed reply
            failure = f"{provider.name}'s reply did not match any title in the catalogue."
            continue

        result = {
            "mode": "model",
            "provider": provider.name,
            "model": provider.model,
            "intro": str(answer.get("intro") or "").replace("\u2011", "-").strip()[:240],
            "understood": filters.describe(),
            "widened": widened,
            "applied": applied.describe(),
            "picks": picks,
            "note": None,
            "remaining": max(0, remaining - 1),
        }
        session.add(
            AssistantQuery(
                query_hash=_hash(question),
                query_text=question,
                answer=result,
                source="model",
                provider=provider.name,
                model=provider.model,
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        )
        await session.commit()
        return result

    return fallback(failure or "The AI providers are busy right now.")


async def _remaining_for(session: AsyncSession, chain: list[Provider]) -> int:
    """Free model calls left today across the whole chain (the UI shows one number)."""
    total = 0
    for provider in chain:
        used = await model_calls_today(session, provider.name)
        total += max(0, provider.daily_limit - used)
    return total


# ---------------------------------------------------------------------------
# Streaming
#
# Everything above builds a complete answer and returns it. The functions below
# do the same work while talking to the browser as it happens, so a person sees
# the intro sentence appear instead of a spinner. The guarantees do not change:
# the model only sees candidates, ids are checked against the catalogue, and the
# facts on screen come from the database.
#
# Server-Sent Events are just lines of `data: {...}` over one long HTTP response.
# The browser reads them with fetch() and a ReadableStream (see the AskPage).
# ---------------------------------------------------------------------------

# Last outcome per provider, kept in memory so /api/assistant/status can explain
# why a provider is not being used. A restart clears it; the Render logs keep the
# full story because every failure is also printed.
PROVIDER_STATE: dict[str, dict] = {}


def note_provider_result(provider: Provider, ok: bool, detail: str = "") -> None:
    state = PROVIDER_STATE.setdefault(provider.name, {"successes": 0, "failures": 0})
    if ok:
        state["successes"] += 1
        state["last_error"] = None
        state["last_error_at"] = None
        state["last_success_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    else:
        state["failures"] += 1
        state["last_error"] = detail[:200]
        state["last_error_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        print(f"[ask] {provider.name} failed: {detail[:300]}", flush=True)


class IntroReader:
    """Pulls the value of the "intro" field out of a JSON reply as it streams.

    The model is answering with one JSON object, so the first thing a person can
    usefully see is the intro string. We watch the buffer for `"intro"`, then for
    its opening quote, then stream the characters inside it. When the closing
    quote arrives, this stops; the picks are read from the finished JSON.
    """

    def __init__(self) -> None:
        self.buffer = ""
        self.started = False
        self.finished = False
        self.sent = 0

    def feed(self, chunk: str) -> str:
        """Return only the intro text that is new since the last call."""
        self.buffer += chunk
        if self.finished:
            return ""

        if not self.started:
            key = self.buffer.find('"intro"')
            if key == -1:
                return ""
            colon = self.buffer.find(":", key)
            if colon == -1:
                return ""
            quote = self.buffer.find('"', colon)
            if quote == -1:
                return ""
            self.started = True
            self.start_index = quote + 1

        raw = self.buffer[self.start_index :]
        end = -1
        index = 0
        while index < len(raw):
            char = raw[index]
            if char == "\\":
                index += 2
                continue
            if char == '"':
                end = index
                break
            index += 1

        available = raw if end == -1 else raw[:end]
        if end != -1:
            self.finished = True

        # A trailing backslash or a half-written \uXXXX escape is not text yet.
        while available and available.endswith("\\"):
            available = available[:-1]
        if "\\u" in available[-6:]:
            cut = available.rfind("\\u")
            if len(available) - cut < 6:
                available = available[:cut]

        new_text = self.decode(available)[self.sent :]
        self.sent += len(new_text)
        return new_text

    @staticmethod
    def decode(text: str) -> str:
        try:
            return json.loads(f'"{text}"')
        except Exception:
            return text.replace("\\n", " ").replace('\\"', '"').replace("\\u2011", "-")


async def _stream_provider(
    provider: Provider, messages: list[dict], first_token_ms: int
):
    """Yield ("delta", text) as the intro arrives, then ("final", (json, usage)).

    Raises RuntimeError with a readable reason when the provider refuses, times
    out, or streams nothing - the caller records that and tries the next one.
    """
    payload = {
        "model": provider.model,
        "messages": messages,
        "temperature": 0.4,
        "max_completion_tokens": 700,
        "stream": True,
        **provider.request_extras,
    }
    headers = {
        "Authorization": f"Bearer {provider.api_key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        **provider.extra_headers,
    }
    reader = IntroReader()
    text = ""
    usage: dict = {}
    # The whole wait for the first token is capped, so a provider that opens a
    # stream and then says nothing cannot hold the page.
    first_token_deadline = time.monotonic() + first_token_ms / 1000.0

    async with httpx.AsyncClient(timeout=provider.timeout_seconds) as client:
        async with client.stream(
            "POST", f"{provider.base_url}/chat/completions", json=payload, headers=headers
        ) as response:
            if response.status_code != 200:
                body = (await response.aread()).decode("utf-8", "replace")[:200]
                raise RuntimeError(f"HTTP {response.status_code}: {body}")

            lines = response.aiter_lines().__aiter__()
            first = True
            while True:
                try:
                    if first:
                        budget = first_token_deadline - time.monotonic()
                        if budget <= 0:
                            raise RuntimeError(f"no first token within {first_token_ms} ms")
                        line = await asyncio.wait_for(lines.__anext__(), timeout=budget)
                    else:
                        line = await lines.__anext__()
                except StopAsyncIteration:
                    break
                except asyncio.TimeoutError:
                    raise RuntimeError(f"no first token within {first_token_ms} ms")
                except Exception as exc:  # connection reset, read timeout
                    raise RuntimeError(f"{type(exc).__name__}: {exc}")

                if not line or not line.startswith("data: "):
                    continue
                data = line[6:].strip()
                if data == "[DONE]":
                    break
                try:
                    event = json.loads(data)
                except Exception:
                    continue
                if event.get("error"):
                    raise RuntimeError(str(event["error"])[:200])
                if event.get("usage"):
                    usage = event["usage"]
                choice = (event.get("choices") or [{}])[0]
                delta = (choice.get("delta") or {}).get("content") or ""
                if delta:
                    text += delta
                    if first:
                        first = False
                    new_intro = reader.feed(delta)
                    if new_intro:
                        yield ("delta", new_intro)

    if not text.strip():
        raise RuntimeError("empty reply")
    return_answer = (read_json_reply(text), usage)
    yield ("final", return_answer)


async def ask_stream(session: AsyncSession, question: str):
    """The whole flow as server-sent events. One event per dict, yielded."""
    question = " ".join(question.split())[:200]
    chain = provider_chain()

    cached = await cached_answer(session, question)
    if cached is not None:
        remaining = await _remaining_for(session, chain)
        yield {"type": "done", "answer": {**cached.answer, "mode": "cache", "remaining": remaining}}
        return

    filters = parse_question(question)
    named = await find_named_title(session, question)
    if named is not None:
        filters.like_title = named.title
    candidates, applied = await retrieve(session, filters)
    widened = applied is not filters
    free = await _free_ids(session, [t.id for t in candidates])
    remaining = await _remaining_for(session, chain)

    yield {
        "type": "start",
        "understood": filters.describe(),
        "widened": widened,
        "applied": applied.describe(),
        "candidates": len(candidates),
        "providers": [provider.name for provider in chain],
    }

    def fallback(note: str) -> dict:
        return {
            "mode": "fallback",
            "provider": None,
            "model": None,
            "intro": "The assistant is resting right now - these are the closest matches in the catalogue.",
            "understood": filters.describe(),
            "widened": widened,
            "applied": applied.describe(),
            "picks": [_pick_payload(title, "", title.id in free) for title in candidates[:5]],
            "note": note + (" Nothing matched every part of that, so these are the closest." if widened else ""),
            "remaining": remaining,
        }

    if not chain:
        yield {"type": "done", "answer": fallback("No AI key is configured on this server.")}
        return
    if remaining <= 0:
        yield {"type": "done", "answer": fallback("Today's free AI allowance is used up. Browse the catalogue as usual; it resets at midnight UTC.")}
        return

    by_id = {title.id: title for title in candidates}
    messages = build_messages(question, candidates)
    failure = "The AI providers are busy right now."
    started = time.monotonic()

    for provider in chain:
        used_today = await model_calls_today(session, provider.name)
        if used_today >= provider.daily_limit:
            failure = f"{provider.name}'s free daily allowance is used up."
            note_provider_result(provider, False, "daily allowance used up")
            continue
        try:
            final: tuple[dict, dict] | None = None
            streamed_any = False
            try:
                async for kind, payload in _stream_provider(
                    provider, messages, settings.assistant_first_token_ms
                ):
                    if kind == "delta":
                        streamed_any = True
                        yield {"type": "delta", "text": payload}
                    else:
                        final = payload
            except Exception:
                if streamed_any:
                    # Some text already reached the page; clear it before the
                    # next provider starts talking, or two intros would mix.
                    yield {"type": "reset"}
                raise
            if final is None:
                raise RuntimeError("stream ended without a reply")
            answer, usage = final
        except Exception as exc:
            failure = f"{provider.name} did not answer ({type(exc).__name__})."
            note_provider_result(provider, False, str(exc))
            continue

        picks = []
        for item in (answer.get("picks") or [])[:6]:
            title = by_id.get(item.get("id"))
            if title is None:  # the model invented an id - drop it, never show it
                continue
            reason = str(item.get("reason") or "").replace("\u2011", "-").strip()[:240]
            picks.append(_pick_payload(title, reason, title.id in free))

        if not picks:
            if streamed_any:
                yield {"type": "reset"}
            failure = f"{provider.name}'s reply did not match any title in the catalogue."
            note_provider_result(provider, False, "reply matched no candidate id")
            continue

        note_provider_result(provider, True)
        result = {
            "mode": "model",
            "provider": provider.name,
            "model": provider.model,
            "intro": str(answer.get("intro") or "").replace("\u2011", "-").strip()[:240],
            "understood": filters.describe(),
            "widened": widened,
            "applied": applied.describe(),
            "picks": picks,
            "note": None,
            "remaining": max(0, remaining - 1),
        }
        session.add(
            AssistantQuery(
                query_hash=_hash(question),
                query_text=question,
                answer=result,
                source="model",
                provider=provider.name,
                model=provider.model,
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        )
        await session.commit()
        yield {"type": "done", "answer": result}
        return

    yield {"type": "done", "answer": fallback(failure)}
