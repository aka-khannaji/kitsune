"""Pydantic request/response models."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=40)
    display_name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def slugish(cls, v: str) -> str:
        if not all(c.isalnum() or c in "._-" for c in v):
            raise ValueError("letters, numbers, dot, dash, underscore only")
        return v.lower()


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    accent: str

    model_config = {"from_attributes": True}


class AuthOut(BaseModel):
    token: str
    user: UserOut


class OfferOut(BaseModel):
    provider: str
    provider_key: str
    icon: str | None
    monetization: str
    url: str | None
    price: float | None
    currency: str | None


class ProviderGroup(BaseModel):
    key: str
    label: str
    note: str
    offers: list[OfferOut]


class WatchBlock(BaseModel):
    region: str
    groups: list[ProviderGroup]
    attribution: str
    updated: str


class CharacterOut(BaseModel):
    name: str
    image: str | None
    role: str | None
    voice_actor: str | None

    model_config = {"from_attributes": True}


class TitleCard(BaseModel):
    id: int
    slug: str
    title: str
    poster: str | None
    banner: str | None
    accent: str | None
    year: int | None
    episodes: int | None
    format: str | None
    score: float | None
    genres: list[str]
    synopsis: str = ""
    rating_avg: float
    rating_count: int
    comment_count: int
    in_watchlist: bool = False
    progress_percent: float | None = None
    free: bool = False
    # Only the history endpoints fill this in: when the title was last opened.
    last_opened: datetime | None = None


class FacetValue(BaseModel):
    value: str
    label: str
    count: int


class FacetGroup(BaseModel):
    key: str          # format | demographic | genre | story
    label: str
    values: list[FacetValue]
    # titles in the catalogue that carry no value for this axis at all. Only
    # the demographic axis has this problem: AniList tags are optional.
    untagged: int = 0


class RowOut(BaseModel):
    key: str
    title: str
    subtitle: str | None = None
    kind: str = "poster"  # poster | continue | ranked
    # Where the heading's chevron goes, when the row has a page behind it.
    href: str | None = None
    items: list[TitleCard]


class BrowseOut(BaseModel):
    total: int
    # Set only when the page was opened from a provider tile, so the applied
    # chip can say "Crunchyroll" instead of the provider key.
    provider_label: str | None = None
    # the page is a browse page first: a hero and category rows, the way the
    # home page is built. `items` is only filled when filters are active.
    hero: list[TitleCard] = []
    rows: list["RowOut"] = []
    items: list[TitleCard] = []
    groups: list[FacetGroup]


class CollectionCard(BaseModel):
    """One franchise on the collections landing."""

    key: str
    title: str
    count: int
    year_label: str
    poster: str | None = None
    banner: str | None = None
    # The first two titles, so the card can show what is inside without a fetch.
    preview: list[str] = []


class CollectionsOut(BaseModel):
    total: int
    items: list[CollectionCard]


class CollectionOut(BaseModel):
    key: str
    title: str
    count: int
    year_label: str
    # Why the order is what it is, in the page's own words.
    note: str
    items: list[TitleCard]


class RailProviderOut(BaseModel):
    """One streaming service on a landing's provider row."""

    provider: str
    provider_key: str
    icon: str | None = None
    count: int


class RailOut(BaseModel):
    """One rail landing: hero, provider row, Top 10 and the themed rails."""

    key: str
    label: str
    tagline: str
    total: int
    hero: list[TitleCard]
    providers: list[RailProviderOut] = []
    rows: list["RowOut"] = []


class HistoryOut(BaseModel):
    """What this member has opened, newest first, plus the rail it implies."""

    items: list[TitleCard]
    because: "RowOut | None" = None


class HistoryIn(BaseModel):
    """A play or an open. Both are the same row; a play carries a position."""

    position_seconds: int = Field(default=0, ge=0)
    duration_seconds: int | None = Field(default=None, gt=0, le=36000)
    episode: int = Field(default=1, ge=1, le=5000)


class AiringEpisodeOut(BaseModel):
    slug: str
    title: str
    poster: str | None = None
    episode: int
    airing_at: int
    day: str
    day_label: str
    time_label: str
    airing_ist: str
    countdown_seconds: int


class AiringDayOut(BaseModel):
    day: str
    label: str
    episodes: list[AiringEpisodeOut] = []


class AiringTitleOut(BaseModel):
    slug: str
    title: str
    poster: str | None = None
    status: str | None = None
    episodes: int | None = None
    note: str
    next_episode: int | None = None
    next_airing_at: int | None = None
    next_airing_ist: str | None = None


class AiringOut(BaseModel):
    generated_at: int
    timezone: str
    window_label: str
    window_start: int
    window_end: int
    days: list[AiringDayOut]
    next_up: list[AiringEpisodeOut] = []
    airing: list[AiringTitleOut] = []
    finished: list[AiringTitleOut] = []
    undated: list[AiringTitleOut] = []
    totals: dict
    stale: bool = False
    note: str | None = None


class HomeOut(BaseModel):
    hero: list[TitleCard]
    rows: list[RowOut]
    live: dict
    # The row of services under the hero. Same shape the rail landings use, so
    # the home page can put it in the same place they do.
    providers: list[RailProviderOut] = []


class CommentOut(BaseModel):
    id: int
    body: str
    created_at: datetime
    user: UserOut


class CollectionRefOut(BaseModel):
    key: str
    title: str
    count: int


class TitleDetail(BaseModel):
    id: int
    slug: str
    title: str
    title_romaji: str | None
    title_native: str | None
    synopsis: str
    poster: str | None
    banner: str | None
    accent: str | None
    genres: list[str]
    studios: list[str]
    score: float | None
    episodes: int | None
    duration: int | None
    status: str | None
    format: str | None
    season: str | None
    year: int | None
    trailer: dict | None
    rating_avg: float
    rating_count: int
    comment_count: int
    my_rating: int | None = None
    in_watchlist: bool = False
    characters: list[CharacterOut]
    # The franchise this title belongs to, when the catalogue's own derivation
    # (app/collections.py) puts it in one. Null for a standalone title.
    collection: CollectionRefOut | None = None
    watch: WatchBlock
    comments: list[CommentOut]
    similar: list[TitleCard]


class RatingIn(BaseModel):
    score: int = Field(ge=1, le=10)


class RatingOut(BaseModel):
    rating_avg: float
    rating_count: int
    my_rating: int


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=600)


class WatchlistIn(BaseModel):
    title_id: int
    action: str = Field(pattern="^(add|remove|toggle)$")


class WatchlistOut(BaseModel):
    title_id: int
    in_watchlist: bool
    replayed: bool = False


class ProgressIn(BaseModel):
    episode: int = Field(ge=1, le=5000)
    position_seconds: int = Field(ge=0)
    duration_seconds: int = Field(gt=0, le=36000)
    expected_updated_at: datetime | None = None


class ProgressOut(BaseModel):
    episode: int
    position_seconds: int
    duration_seconds: int
    updated_at: datetime
    percent: float


class AskIn(BaseModel):
    """One question from the assistant box.

    `session_id` is a random string the browser makes once and keeps in
    localStorage. It is not a login and holds no personal data; it only lets the
    rate limiter count per browser instead of per server.
    """

    query: str = Field(min_length=3, max_length=200)
    session_id: str = Field(min_length=8, max_length=64)

    @field_validator("query")
    @classmethod
    def not_only_space(cls, value: str) -> str:
        """Spaces and punctuation alone are not a question - reject them here."""
        cleaned = " ".join(value.split())
        if len(cleaned) < 3:
            raise ValueError("query needs at least 3 letters or digits")
        return cleaned


class AskPickOut(BaseModel):
    id: int
    slug: str = ""
    title: str
    poster: str | None
    year: int | None
    episodes: int | None
    format: str | None
    score: float | None
    genres: list[str]
    free: bool
    reason: str = ""
    # one true line about why this fits the viewer's own ratings; null when
    # there is no rating overlap to point at
    why: str | None = None
    tags: list[str] = []
    # where the title came from: a local page path, or the AniList page URL
    url: str | None = None
    official: list[dict] = []


class AskOut(BaseModel):
    # model = answered by the AI, cache = reused from an earlier identical
    # question, fallback = no AI available (quota, outage) so plain results
    mode: str
    # which provider and model answered; null in fallback mode
    provider: str | None = None
    model: str | None = None
    # "anilist" when the picks came from the live tool, "catalogue" otherwise
    source: str = "catalogue"
    intro: str
    # one factual line about the set, computed server-side from the picks
    overview: str = ""
    # set only when the ask was too vague to answer: one question, 2-3 options
    clarify: dict | None = None
    # what we understood from the question, and - when the catalogue had nothing
    # that matched every part - what we widened it to
    understood: str
    widened: bool = False
    applied: str = ""
    picks: list[AskPickOut]
    note: str | None = None
    remaining: int = 0
    # set when the offensive-language guard answered instead of the model: the
    # page shows the line as a plain reply and skips the "nothing matches" note
    refused: bool = False
    # true when the answer used the viewer's own ratings
    personalized: bool = False
    # set for a signed-in viewer who has not rated anything yet
    personal_note: str | None = None
