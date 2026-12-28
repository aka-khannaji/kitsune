"""SQLAlchemy models.

The catalogue is deliberately source-agnostic: `source` + `source_id` hold either
a TMDB id (production path) or the AniList id the demo seed uses, so swapping the
importer never touches the schema.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    username: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    accent: Mapped[str] = mapped_column(String(9), default="#ff3d5a")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Title(Base):
    __tablename__ = "titles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(16), default="anilist")
    source_id: Mapped[str] = mapped_column(String(32), index=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    title: Mapped[str] = mapped_column(String(240))
    title_romaji: Mapped[str | None] = mapped_column(String(240))
    title_native: Mapped[str | None] = mapped_column(String(240))
    synopsis: Mapped[str] = mapped_column(Text, default="")
    poster: Mapped[str | None] = mapped_column(String(200))
    banner: Mapped[str | None] = mapped_column(String(200))
    accent: Mapped[str | None] = mapped_column(String(9))
    genres: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list)
    studios: Mapped[list[str]] = mapped_column(ARRAY(String(80)), default=list)
    score: Mapped[float | None] = mapped_column(Numeric(4, 2))
    episodes: Mapped[int | None] = mapped_column(Integer)
    duration: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str | None] = mapped_column(String(40))
    format: Mapped[str | None] = mapped_column(String(24))
    season: Mapped[str | None] = mapped_column(String(12))
    year: Mapped[int | None] = mapped_column(Integer)
    popularity: Mapped[int | None] = mapped_column(Integer)
    trailer: Mapped[dict | None] = mapped_column(JSONB)
    buckets: Mapped[list[str]] = mapped_column(ARRAY(String(24)), default=list)
    # AniList has no demographic field, so these are read off its tags; see
    # app/taxonomy.py. Empty means the title carries no demographic tag, which
    # is honest rather than a missing value we filled in ourselves.
    demographics: Mapped[list[str]] = mapped_column(ARRAY(String(20)), default=list)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    characters: Mapped[list["TitleCharacter"]] = relationship(
        back_populates="title", cascade="all, delete-orphan", lazy="selectin"
    )
    offers: Mapped[list["WatchOffer"]] = relationship(
        back_populates="title", cascade="all, delete-orphan", lazy="selectin"
    )


class TitleCharacter(Base):
    __tablename__ = "title_characters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title_id: Mapped[int] = mapped_column(ForeignKey("titles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    image: Mapped[str | None] = mapped_column(String(300))
    role: Mapped[str | None] = mapped_column(String(24))
    voice_actor: Mapped[str | None] = mapped_column(String(120))

    title: Mapped[Title] = relationship(back_populates="characters")


class WatchOffer(Base):
    """One legal streaming/rental/buy offer for one title in one region."""

    __tablename__ = "watch_offers"
    __table_args__ = (
        UniqueConstraint("title_id", "region", "provider_key", "monetization", name="uq_offer"),
        Index("ix_offers_title_region", "title_id", "region"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title_id: Mapped[int] = mapped_column(ForeignKey("titles.id", ondelete="CASCADE"))
    region: Mapped[str] = mapped_column(String(2), default="IN")
    provider: Mapped[str] = mapped_column(String(80))
    provider_key: Mapped[str] = mapped_column(String(60))
    icon: Mapped[str | None] = mapped_column(String(300))
    monetization: Mapped[str] = mapped_column(String(16))  # FLATRATE | FREE | ADS | RENT | BUY
    presentation: Mapped[str | None] = mapped_column(String(12))
    url: Mapped[str | None] = mapped_column(String(600))
    price: Mapped[float | None] = mapped_column(Numeric(8, 2))
    currency: Mapped[str | None] = mapped_column(String(3))

    title: Mapped[Title] = relationship(back_populates="offers")


class TitleStats(Base):
    """Single row per title. Every write here is a delta applied inside one
    UPDATE, which is what keeps the aggregate correct under concurrent ratings."""

    __tablename__ = "title_stats"

    title_id: Mapped[int] = mapped_column(ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True)
    rating_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    rating_sum: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    rating_avg: Mapped[float] = mapped_column(Numeric(4, 2), default=0, server_default=text("0"))
    comment_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    watchers: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Rating(Base):
    __tablename__ = "ratings"
    __table_args__ = (CheckConstraint("score BETWEEN 1 AND 10", name="ck_rating_range"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    title_id: Mapped[int] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    score: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Comment(Base):
    __tablename__ = "comments"
    __table_args__ = (Index("ix_comments_title_created", "title_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title_id: Mapped[int] = mapped_column(ForeignKey("titles.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(lazy="joined")


class WatchlistItem(Base):
    __tablename__ = "watchlist"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    title_id: Mapped[int] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WatchProgress(Base):
    __tablename__ = "watch_progress"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    title_id: Mapped[int] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    episode: Mapped[int] = mapped_column(Integer, default=1)
    position_seconds: Mapped[int] = mapped_column(Integer, default=0)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=1440)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class IdempotencyKey(Base):
    """Stops a retried POST (double-click, flaky network) from writing twice."""

    __tablename__ = "idempotency_keys"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    endpoint: Mapped[str] = mapped_column(String(120))
    state: Mapped[str] = mapped_column(String(12), default="in_flight")
    status_code: Mapped[int | None] = mapped_column(Integer)
    body: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ActivityEvent(Base):
    __tablename__ = "activity"
    __table_args__ = (Index("ix_activity_created", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    title_id: Mapped[int | None] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AssistantQuery(Base):
    """One row per "Ask Kitsune" question.

    The same table does three jobs, which is why it has both an answer column and
    a usage column:
      * cache   - `answer` holds the finished reply, keyed by `query_hash`
      * budget  - counting rows with source='model' since midnight gives the
                  number of paid-for (well, quota-spending) calls today
      * audit   - what people asked, and what the model cost in tokens
    """

    __tablename__ = "assistant_queries"
    __table_args__ = (Index("ix_assistant_created", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    query_hash: Mapped[str] = mapped_column(String(64), unique=True)
    query_text: Mapped[str] = mapped_column(String(240))
    answer: Mapped[dict] = mapped_column(JSONB, default=dict)
    # model = the language model answered, cache = reused, fallback = no model
    source: Mapped[str] = mapped_column(String(12), default="model")
    # which provider answered: OpenRouter, Groq, or none for a fallback row
    provider: Mapped[str | None] = mapped_column(String(24))
    model: Mapped[str | None] = mapped_column(String(80))
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AniListCache(Base):
    """One row per distinct AniList search, so a repeated question costs a read.

    The key is the JSON of the query variables, so "action under 12 episodes"
    and "action under 13 episodes" are separate rows. The payload is the list of
    normalised titles we would otherwise re-fetch.
    """

    __tablename__ = "anilist_cache"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    payload: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Lead(Base):
    """One enquiry from the landing page.

    Everything is a plain string because the form is filled by hand and the
    field types are not ours to trust. `ts` is whatever timestamp the page sent,
    kept as sent; `created_at` is when the row actually landed, which is the one
    that cannot be forged.
    """

    __tablename__ = "leads"

    __table_args__ = (Index("ix_leads_created", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    business: Mapped[str | None] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(40))
    niche: Mapped[str | None] = mapped_column(String(80))
    demo: Mapped[str | None] = mapped_column(String(300))
    page: Mapped[str | None] = mapped_column(String(300))
    ts: Mapped[str | None] = mapped_column(String(40))
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
