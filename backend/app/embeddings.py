"""Embeddings for Ask's catalogue.

One question needs one vector; the catalogue needs 78 of them, computed once and
stored. Nothing here is called on a page render except the single query embed.

Providers, in the order `provider()` picks them:

  openrouter  - OpenRouter's embeddings endpoint, using the key the assistant
                already has. Paid per token at OpenRouter's rates (a fraction of
                a cent for the whole catalogue), so it only runs when a key is
                present and the account can pay for it.
  gemini      - Google's text-embedding-004 on the free tier. Needs
                GEMINI_API_KEY or GOOGLE_API_KEY.
  local       - fastembed (ONNX) on the box itself, no key and no network. Off
                by default because the free instance has 512MB and a model costs
                about 150MB of it.
  hash        - a deterministic character-n-gram vector. Not semantic: it is
                here so the pipeline can be tested and measured with no key at
                all, and it says so in its name. Never used when a real provider
                is configured.

Every provider returns the same shape: a list of float lists, one per input, all
the same length. `dimensions()` is what the vector column is sized for.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from dataclasses import dataclass

import httpx

# The dimension each provider produces. The column is created for the configured
# one; changing provider means re-running the backfill.
DIMENSIONS = {
    "openrouter": 1536,
    "gemini": 768,
    "local": 384,
    "hash": 512,
}

OPENROUTER_MODEL = os.environ.get("EMBEDDINGS_OPENROUTER_MODEL", "openai/text-embedding-3-small")
GEMINI_MODEL = os.environ.get("EMBEDDINGS_GEMINI_MODEL", "text-embedding-004")


# A provider that failed once is not asked again for a while: an embeddings
# call that 402s on every question would cost a second of latency for nothing.
_FAILED: dict = {"provider": None, "at": 0.0}
COOLDOWN_SECONDS = 600


def provider() -> str | None:
    """Which embedding provider this deployment can actually use."""
    chosen = (os.environ.get("EMBEDDINGS_PROVIDER") or "").strip().lower()
    if chosen in DIMENSIONS:
        return chosen
    if os.environ.get("OPENROUTER_API_KEY"):
        return "openrouter"
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return "gemini"
    if os.environ.get("EMBEDDINGS_LOCAL") == "1":
        return "local"
    return None


def dimensions() -> int:
    return DIMENSIONS[provider() or "hash"]


def _normalise(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / length for value in vector]


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------


def _openrouter(texts: list[str]) -> list[list[float]]:
    key = os.environ["OPENROUTER_API_KEY"]
    response = httpx.post(
        "https://openrouter.ai/api/v1/embeddings",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": OPENROUTER_MODEL, "input": texts},
        timeout=45.0,
    )
    response.raise_for_status()
    payload = response.json()
    rows = sorted(payload["data"], key=lambda row: row.get("index", 0))
    return [_normalise(row["embedding"]) for row in rows]


def _gemini(texts: list[str]) -> list[list[float]]:
    key = os.environ.get("GEMINI_API_KEY") or os.environ["GOOGLE_API_KEY"]
    response = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:batchEmbedContents",
        params={"key": key},
        json={
            "requests": [
                {"model": f"models/{GEMINI_MODEL}", "content": {"parts": [{"text": text}]}}
                for text in texts
            ]
        },
        timeout=45.0,
    )
    response.raise_for_status()
    return [_normalise(row["values"]) for row in response.json()["embeddings"]]


def _local(texts: list[str]) -> list[list[float]]:
    from fastembed import TextEmbedding  # imported only when asked for

    model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    return [_normalise(list(vector)) for vector in model.embed(texts)]


def _hash(text: str) -> list[float]:
    """Deterministic character n-grams, hashed into a fixed number of buckets.

    This is a lexical vector, not a semantic one: "cosy" and "gentle everyday
    life" do not land near each other. It exists so the retrieval pipeline can be
    exercised and measured without any key, and it is never chosen when a real
    provider is configured.
    """
    size = DIMENSIONS["hash"]
    vector = [0.0] * size
    cleaned = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    for word in cleaned.split():
        for start in range(max(1, len(word) - 2)):
            gram = word[start:start + 3]
            bucket = int(hashlib.blake2b(gram.encode(), digest_size=4).hexdigest(), 16) % size
            vector[bucket] += 1.0
    return _normalise(vector)


# ---------------------------------------------------------------------------
# The one entry point
# ---------------------------------------------------------------------------


def embed(texts: list[str]) -> list[list[float]]:
    """Vectors for these texts, from whichever provider is configured."""
    import time

    texts = [text if text and text.strip() else " " for text in texts]
    chosen = provider()
    if chosen and _FAILED["provider"] == chosen and time.monotonic() - _FAILED["at"] < COOLDOWN_SECONDS:
        return [_hash(text) for text in texts]
    try:
        if chosen == "openrouter":
            return _openrouter(texts)
        if chosen == "gemini":
            return _gemini(texts)
        if chosen == "local":
            return _local(texts)
    except Exception as exc:
        print(f"[embeddings] {chosen} failed: {type(exc).__name__}: {exc}", flush=True)
        _FAILED.update({"provider": chosen, "at": time.monotonic()})
        raise
    return [_hash(text) for text in texts]


def embed_one(text: str) -> list[float]:
    return embed([text])[0]


def title_text(row) -> str:
    """What a title is embedded as.

    Title, genres and synopsis carry the meaning; the "who is this for" line is
    written from the row's own fields so the vector knows the mood a title suits
    without inventing anything the catalogue does not store.
    """
    def field(name, default=""):
        value = row.get(name, default) if isinstance(row, dict) else getattr(row, name, default)
        return value or default

    genres = field("genres", [])
    parts = [
        field("title"),
        ", ".join(genres) if isinstance(genres, list) else str(genres),
        field("synopsis")[:600],
        audience_line(row),
    ]
    return "\n".join(part for part in parts if part)


# Mood words a synopsis rarely says out loud. They are added to the embedded
# text, not to the answer: the pick still cites only catalogue fields.
MOOD_HINTS = {
    "Slice of Life": "quiet everyday life, comfort watch, gentle pace",
    "Comedy": "funny, light, something to unwind with",
    "Romance": "love story, feelings, relationships",
    "Drama": "emotional, character study, moving",
    "Thriller": "tense, suspense, dark",
    "Psychological": "mind games, unsettling, clever",
    "Horror": "scary, dread",
    "Fantasy": "other world, magic, adventure",
    "Action": "fights, momentum, spectacle",
    "Sports": "team, training, competition",
    "Music": "performance, sound, band",
}


def audience_line(row) -> str:
    genres = row.get("genres") if isinstance(row, dict) else getattr(row, "genres", [])
    hints = [MOOD_HINTS[genre] for genre in (genres or []) if genre in MOOD_HINTS]
    if not hints:
        return ""
    return "Good for: " + "; ".join(hints[:4])


@dataclass
class Vector:
    title_id: int
    values: list[float]


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return dot  # both sides are normalised


def to_sql_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.6f}" for value in vector) + "]"


def from_sql_literal(text: str) -> list[float]:
    return json.loads(text) if text else []
