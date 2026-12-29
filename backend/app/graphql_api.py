"""A small GraphQL layer beside the REST API.

The REST endpoints stay exactly as they are: this file mounts one extra endpoint
at /graphql that answers the same questions in one request instead of four.

How it is put together, in the order it is worth reading:
  1. The types below describe the shape of the data. GraphQL asks you to write
     the shape down first, then the functions that fill it.
  2. The helpers (`card_of`, `detail_of`, ...) translate the objects the REST
     code already returns into those types. No query logic is duplicated: the
     resolvers call the existing REST handler functions.
  3. `Query` holds the reads, `Mutation` holds the writes.
  4. `graphql_router` is what app/main.py mounts at /graphql.

Auth: the same bearer token the REST API uses, read from the Authorization
header. A request with no token still works for public reads; the mutations and
`inWatchlist` fields simply have no user.
"""
from __future__ import annotations

from datetime import datetime

import strawberry
from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse
from strawberry.fastapi import GraphQLRouter

from .db import SessionLocal
from .routers import catalog, community
from .schemas import AiringOut, CommentIn, RatingIn, WatchlistIn
from .security import user_from_token


# --------------------------------------------------------------------------
# Types: what a client can ask for. Only the fields the app actually uses are
# here; adding a field later is a one-line change.
# --------------------------------------------------------------------------
@strawberry.type
class TitleCard:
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
    synopsis: str
    rating_avg: float
    rating_count: int
    comment_count: int
    in_watchlist: bool
    free: bool


@strawberry.type
class Row:
    key: str
    title: str
    subtitle: str | None
    kind: str
    items: list[TitleCard]


@strawberry.type
class Home:
    hero: list[TitleCard]
    rows: list[Row]


@strawberry.type
class FacetValue:
    value: str
    label: str
    count: int


@strawberry.type
class FacetGroup:
    key: str
    label: str
    values: list[FacetValue]
    untagged: int


@strawberry.type
class Browse:
    total: int
    hero: list[TitleCard]
    rows: list[Row]
    items: list[TitleCard]
    groups: list[FacetGroup]


@strawberry.type
class Character:
    name: str
    image: str | None
    role: str | None
    voice_actor: str | None


@strawberry.type
class Offer:
    provider: str
    provider_key: str
    icon: str | None
    monetization: str
    url: str | None
    price: float | None
    currency: str | None


@strawberry.type
class ProviderGroup:
    key: str
    label: str
    note: str
    offers: list[Offer]


@strawberry.type
class WatchBlock:
    region: str
    groups: list[ProviderGroup]
    attribution: str
    updated: str


@strawberry.type
class CommentUser:
    username: str
    display_name: str
    accent: str


@strawberry.type
class Comment:
    id: int
    body: str
    created_at: datetime
    user: CommentUser


@strawberry.type
class Trailer:
    id: str
    site: str
    name: str | None


@strawberry.type
class CollectionRef:
    key: str
    title: str
    count: int


@strawberry.type
class TitleDetail:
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
    trailer: Trailer | None
    rating_avg: float
    rating_count: int
    comment_count: int
    my_rating: int | None
    in_watchlist: bool
    characters: list[Character]
    watch: WatchBlock
    comments: list[Comment]
    similar: list[TitleCard]
    collection: CollectionRef | None


@strawberry.type
class AiringEpisode:
    slug: str
    title: str
    poster: str | None
    episode: int
    day_label: str
    time_label: str
    airing_ist: str
    countdown_seconds: int


@strawberry.type
class AiringDay:
    day: str
    label: str
    episodes: list[AiringEpisode]


@strawberry.type
class Airing:
    timezone: str
    window_label: str
    days: list[AiringDay]
    next_up: list[AiringEpisode]
    stale: bool


@strawberry.type
class WatchlistResult:
    title_id: int
    in_watchlist: bool


@strawberry.type
class RatingResult:
    title_id: int
    rating_avg: float
    rating_count: int
    my_rating: int


# --------------------------------------------------------------------------
# Translation helpers: REST object -> GraphQL type.
# --------------------------------------------------------------------------
def card_of(item) -> TitleCard:
    return TitleCard(
        id=item.id,
        slug=item.slug,
        title=item.title,
        poster=item.poster,
        banner=item.banner,
        accent=item.accent,
        year=item.year,
        episodes=item.episodes,
        format=item.format,
        score=item.score,
        genres=list(item.genres),
        synopsis=item.synopsis,
        rating_avg=item.rating_avg,
        rating_count=item.rating_count,
        comment_count=item.comment_count,
        in_watchlist=item.in_watchlist,
        free=item.free,
    )


def row_of(row) -> Row:
    return Row(
        key=row.key,
        title=row.title,
        subtitle=row.subtitle,
        kind=row.kind,
        items=[card_of(item) for item in row.items],
    )


def comment_of(comment) -> Comment:
    return Comment(
        id=comment.id,
        body=comment.body,
        created_at=comment.created_at,
        user=CommentUser(
            username=comment.user.username,
            display_name=comment.user.display_name,
            accent=comment.user.accent,
        ),
    )


def watch_of(block) -> WatchBlock:
    return WatchBlock(
        region=block.region,
        attribution=block.attribution,
        updated=block.updated,
        groups=[
            ProviderGroup(
                key=group.key,
                label=group.label,
                note=group.note,
                offers=[
                    Offer(
                        provider=offer.provider,
                        provider_key=offer.provider_key,
                        icon=offer.icon,
                        monetization=offer.monetization,
                        url=offer.url,
                        price=offer.price,
                        currency=offer.currency,
                    )
                    for offer in group.offers
                ],
            )
            for group in block.groups
        ],
    )


def detail_of(item) -> TitleDetail:
    return TitleDetail(
        id=item.id,
        slug=item.slug,
        title=item.title,
        title_romaji=item.title_romaji,
        title_native=item.title_native,
        synopsis=item.synopsis,
        poster=item.poster,
        banner=item.banner,
        accent=item.accent,
        genres=list(item.genres),
        studios=list(item.studios),
        score=item.score,
        episodes=item.episodes,
        duration=item.duration,
        status=item.status,
        format=item.format,
        season=item.season,
        year=item.year,
        trailer=(
            Trailer(
                id=str(item.trailer.get("id", "")).strip(),
                site=str(item.trailer.get("site", "")).strip().lower(),
                name=item.trailer.get("name"),
            )
            if item.trailer
            else None
        ),
        rating_avg=item.rating_avg,
        rating_count=item.rating_count,
        comment_count=item.comment_count,
        my_rating=item.my_rating,
        in_watchlist=item.in_watchlist,
        characters=[
            Character(name=c.name, image=c.image, role=c.role, voice_actor=c.voice_actor)
            for c in item.characters
        ],
        watch=watch_of(item.watch),
        comments=[comment_of(c) for c in item.comments],
        similar=[card_of(c) for c in item.similar],
        collection=(
            CollectionRef(key=item.collection.key, title=item.collection.title, count=item.collection.count)
            if getattr(item, "collection", None)
            else None
        ),
    )


def airing_episode_of(ep) -> AiringEpisode:
    return AiringEpisode(
        slug=ep.slug,
        title=ep.title,
        poster=ep.poster,
        episode=ep.episode,
        day_label=ep.day_label,
        time_label=ep.time_label,
        airing_ist=ep.airing_ist,
        countdown_seconds=ep.countdown_seconds,
    )


def airing_of(payload) -> Airing:
    return Airing(
        timezone=payload.timezone,
        window_label=payload.window_label,
        stale=payload.stale,
        next_up=[airing_episode_of(ep) for ep in payload.next_up],
        days=[
            AiringDay(
                day=day.day,
                label=day.label,
                episodes=[airing_episode_of(ep) for ep in day.episodes],
            )
            for day in payload.days
        ],
    )


# --------------------------------------------------------------------------
# Context: one database session and the signed-in user (or None) per request.
# --------------------------------------------------------------------------
async def get_context(request: Request):
    async with SessionLocal() as session:
        user = None
        header = request.headers.get("authorization", "")
        if header.lower().startswith("bearer "):
            user = await user_from_token(header.split(" ", 1)[1], session)
        yield {"session": session, "user": user}


def need_user(info):
    """Mutations require a signed-in person, exactly like the REST routes."""
    user = info.context["user"]
    if user is None:
        raise strawberry.exceptions.GraphQLError("Sign in to continue")
    return user


async def guarded(call):
    """Turn a FastAPI HTTPException into a readable GraphQL error.

    Without this a 404 from the REST handler would reach the client as an
    opaque "internal server error", which is useless to debug.
    """
    try:
        return await call
    except HTTPException as exc:
        raise strawberry.exceptions.GraphQLError(str(exc.detail)) from exc


# --------------------------------------------------------------------------
# Reads
# --------------------------------------------------------------------------
@strawberry.type
class Query:
    @strawberry.field
    async def home(self, info: strawberry.Info) -> Home:
        payload = await catalog.home(
            session=info.context["session"], user=info.context["user"]
        )
        return Home(hero=[card_of(item) for item in payload.hero], rows=[row_of(row) for row in payload.rows])

    @strawberry.field
    async def search(
        self,
        info: strawberry.Info,
        q: str = "",
        genre: str | None = None,
        free: bool = False,
        limit: int = 24,
    ) -> list[TitleCard]:
        cards = await catalog.search(
            q=q,
            genre=genre,
            free=free,
            limit=limit,
            session=info.context["session"],
            user=info.context["user"],
        )
        return [card_of(item) for item in cards]

    @strawberry.field
    async def browse(
        self,
        info: strawberry.Info,
        format: str | None = None,
        demographic: str | None = None,
        genre: str | None = None,
        story: str | None = None,
        sort: str = "popularity",
    ) -> Browse:
        payload = await catalog.browse(
            format=format,
            demographic=demographic,
            genre=genre,
            story=story,
            sort=sort,
            limit=60,  # the REST default; a Query() default only exists for FastAPI
            session=info.context["session"],
            user=info.context["user"],
        )
        return Browse(
            total=payload.total,
            hero=[card_of(item) for item in payload.hero],
            rows=[row_of(row) for row in payload.rows],
            items=[card_of(item) for item in payload.items],
            groups=[
                FacetGroup(
                    key=group.key,
                    label=group.label,
                    untagged=group.untagged,
                    values=[FacetValue(value=v.value, label=v.label, count=v.count) for v in group.values],
                )
                for group in payload.groups
            ],
        )

    @strawberry.field
    async def title(self, info: strawberry.Info, slug: str, region: str = "IN") -> TitleDetail | None:
        try:
            payload = await catalog.title_detail(
                slug=slug,
                region=region,
                session=info.context["session"],
                user=info.context["user"],
            )
        except HTTPException as exc:
            if exc.status_code == 404:
                return None
            raise
        return detail_of(payload)

    @strawberry.field
    async def airing(self, info: strawberry.Info, days: int = 7) -> Airing:
        # airing.calendar() hands back a plain dict (FastAPI normally validates it
        # into AiringOut on the way out). Turning it into the model here keeps the
        # translation helper below readable.
        payload = AiringOut(**await catalog.airing_calendar(days=days, session=info.context["session"]))
        return airing_of(payload)

    @strawberry.field
    async def watchlist(self, info: strawberry.Info) -> list[TitleCard]:
        """The signed-in person's saved titles, in the order they were added.

        The REST route returns plain rows without rating numbers, so the stats
        are read here with the same helper the catalogue uses.
        """
        user = need_user(info)
        session = info.context["session"]
        rows = await community.my_watchlist(session=session, user=user)
        stats = await catalog._stats_map(session, [row["id"] for row in rows])
        cards = []
        for row in rows:
            stat = stats.get(row["id"])
            cards.append(
                TitleCard(
                    id=row["id"],
                    slug=row["slug"],
                    title=row["title"],
                    poster=row["poster"],
                    banner=None,
                    accent=None,
                    year=row["year"],
                    episodes=row["episodes"],
                    format=None,
                    score=None,
                    genres=list(row["genres"] or []),
                    synopsis="",
                    rating_avg=float(stat.rating_avg) if stat else 0.0,
                    rating_count=stat.rating_count if stat else 0,
                    comment_count=stat.comment_count if stat else 0,
                    in_watchlist=True,
                    free=False,
                )
            )
        return cards


# --------------------------------------------------------------------------
# Writes
# --------------------------------------------------------------------------
@strawberry.type
class Mutation:
    @strawberry.mutation
    async def set_watchlist(self, info: strawberry.Info, title_id: int, action: str = "toggle") -> WatchlistResult:
        user = need_user(info)
        result = await guarded(
            community.mutate_watchlist(
                payload=WatchlistIn(title_id=title_id, action=action),
                session=info.context["session"],
                user=user,
                idempotency_key=None,
            )
        )
        return WatchlistResult(title_id=result.title_id, in_watchlist=result.in_watchlist)

    @strawberry.mutation
    async def rate_title(self, info: strawberry.Info, title_id: int, score: int) -> RatingResult:
        user = need_user(info)
        result = await guarded(
            community.upsert_rating(
                title_id=title_id,
                payload=RatingIn(score=score),
                session=info.context["session"],
                user=user,
            )
        )
        return RatingResult(
            title_id=title_id,
            rating_avg=result.rating_avg,
            rating_count=result.rating_count,
            my_rating=result.my_rating,
        )

    @strawberry.mutation
    async def clear_rating(self, info: strawberry.Info, title_id: int) -> bool:
        user = need_user(info)
        await guarded(
            community.remove_rating(
                title_id=title_id, session=info.context["session"], user=user
            )
        )
        return True

    @strawberry.mutation
    async def post_comment(self, info: strawberry.Info, title_id: int, body: str) -> Comment:
        user = need_user(info)
        # The REST handler sets a Retry-After header when the rate limit trips,
        # so it wants a Response object; GraphQL has no headers to set here.
        result = await guarded(
            community.add_comment(
                title_id=title_id,
                payload=CommentIn(body=body),
                response=Response(),
                session=info.context["session"],
                user=user,
            )
        )
        return comment_of(result)


schema = strawberry.Schema(query=Query, mutation=Mutation)

graphql_router = GraphQLRouter(schema, context_getter=get_context)


def warm_schema() -> int:
    """Validate the schema once, during startup.

    The schema object is built when this module is imported; printing its SDL
    walks every type and field, so a schema that would fail on a query fails at
    boot instead. Returns the SDL length, which the startup log prints.
    """
    return len(schema.as_str())
