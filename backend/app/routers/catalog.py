"""Catalogue endpoints: home rows, search, one title with its watch offers."""
from __future__ import annotations

import pathlib

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .. import airing as airing_schedule
from .. import collections as collection_index
from .. import rails
from ..config import settings
from ..db import get_session
from ..models import Comment, Rating, Title, TitleStats, WatchOffer, WatchlistItem, WatchProgress
from ..realtime import manager
from ..schemas import (
    CollectionRefOut,
    AiringOut,
    BrowseOut,
    CharacterOut,
    CommentOut,
    FacetGroup,
    FacetValue,
    HomeOut,
    OfferOut,
    ProviderGroup,
    CollectionCard,
    CollectionOut,
    CollectionsOut,
    RailOut,
    RailProviderOut,
    RowOut,
    TitleCard,
    TitleDetail,
    UserOut,
    WatchBlock,
)
from ..security import optional_user
from ..taxonomy import (
    DEMOGRAPHIC_TAGS,
    FORMAT_GROUPS,
    GENRE_ORDER,
    STORY_TAGS,
    format_matches,
)
from ..models import User

router = APIRouter(prefix="/api/catalog", tags=["catalog"])

GROUP_LABELS = [
    ("FLATRATE", "flatrate", "Included with a subscription", "Stream free if you already pay for the service"),
    ("FREE", "free", "Free to watch", "No subscription and no ads"),
    ("ADS", "ads", "Free with ads", "Ad-supported, no subscription needed"),
    ("RENT", "rent", "Rent", "Pay per title, usually for 48 hours"),
    ("BUY", "buy", "Buy", "Keep it in your library"),
]


# Small WebP variants are written by tools/make_image_variants.py. A card is
# about 104 CSS pixels wide, so the 420px original is wasted bytes on a phone.
_ART_DIR = pathlib.Path(settings.media_dir)
_SMALL_VARIANTS = {file.name for file in _ART_DIR.glob("*-sm.webp")} if _ART_DIR.is_dir() else set()


def media_url(filename: str | None) -> str | None:
    if not filename:
        return None
    # An imported title carries AniList's own CDN URL; only the demo seed's
    # artwork lives under /media/. Prefixing a remote URL would 404 every card.
    if filename.startswith(("http://", "https://")):
        return filename
    small = f"{pathlib.Path(filename).stem}-sm.webp"
    return f"/media/{small}" if small in _SMALL_VARIANTS else f"/media/{filename}"


FREE_TYPES = ("FREE", "ADS")


def free_exists():
    """A title counts as free to watch when it has a legal FREE or ad-supported
    offer for the region. JustWatch is the source, so nothing here is a mirror."""
    return exists().where(
        WatchOffer.title_id == Title.id,
        WatchOffer.region == "IN",
        WatchOffer.monetization.in_(FREE_TYPES),
    )


def card(title: Title, stats: TitleStats | None, *, in_watchlist: bool = False,
         progress: float | None = None, is_free: bool = False) -> TitleCard:
    return TitleCard(
        id=title.id,
        slug=title.slug,
        title=title.title,
        poster=media_url(title.poster),
        banner=media_url(title.banner),
        accent=title.accent,
        year=title.year,
        episodes=title.episodes,
        format=title.format,
        score=float(title.score) if title.score is not None else None,
        genres=list(title.genres or []),
        synopsis=(title.synopsis or "")[:320],
        rating_avg=float(stats.rating_avg) if stats else 0.0,
        rating_count=stats.rating_count if stats else 0,
        comment_count=stats.comment_count if stats else 0,
        in_watchlist=in_watchlist,
        progress_percent=progress,
        free=is_free,
    )


async def _stats_map(session: AsyncSession, ids: list[int]) -> dict[int, TitleStats]:
    if not ids:
        return {}
    rows = (await session.execute(select(TitleStats).where(TitleStats.title_id.in_(ids)))).scalars()
    return {s.title_id: s for s in rows}


async def _watchlist_ids(session: AsyncSession, user: User | None) -> set[int]:
    if user is None:
        return set()
    rows = await session.execute(select(WatchlistItem.title_id).where(WatchlistItem.user_id == user.id))
    return {r[0] for r in rows}


async def _titles_by_bucket(session: AsyncSession, bucket: str, limit: int) -> list[Title]:
    rows = await session.execute(
        select(Title)
        .where(Title.buckets.contains([bucket]))
        .order_by(Title.popularity.desc().nullslast())
        .limit(limit)
    )
    return list(rows.scalars())


@router.get("/home", response_model=HomeOut)
async def home(
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    return await build_home(session, user)


async def build_home(session: AsyncSession, user: User | None):
    """The home payload. Also called by the HTML route, which inlines it so the
    first paint does not wait for a second round trip."""
    wl = await _watchlist_ids(session, user)

    trending = await _titles_by_bucket(session, "trending", 24)
    top = await _titles_by_bucket(session, "top", 10)
    seasonal = await _titles_by_bucket(session, "seasonal", 18)
    classics = await _titles_by_bucket(session, "classics", 18)
    popular = await _titles_by_bucket(session, "popular", 24)

    free_rows = await session.execute(
        select(Title).where(free_exists()).order_by(Title.popularity.desc().nullslast()).limit(20)
    )
    free_titles = list(free_rows.scalars())

    hero_pool = [t for t in popular if t.banner][:6] or popular[:6]

    progress_rows: list[tuple[Title, WatchProgress]] = []
    if user is not None:
        res = await session.execute(
            select(Title, WatchProgress)
            .join(WatchProgress, WatchProgress.title_id == Title.id)
            .where(WatchProgress.user_id == user.id)
            .order_by(WatchProgress.updated_at.desc())
            .limit(12)
        )
        progress_rows = [(t, p) for t, p in res.all()]

    # The history rail: the last thing opened decides it. Genres are the only
    # signal the catalogue shares between titles, so "because you watched X"
    # means "same genres, a different story" and never the same title twice.
    because_seed: Title | None = progress_rows[0][0] if progress_rows else None
    because: list[Title] = []
    if because_seed is not None:
        seen = {t.id for t, _ in progress_rows}
        because = list(
            (
                await session.execute(
                    select(Title)
                    .where(
                        Title.id != because_seed.id,
                        Title.id.notin_(seen),
                        Title.genres.overlap(because_seed.genres or []),
                    )
                    .order_by(Title.popularity.desc().nullslast())
                    .limit(12)
                )
            ).scalars()
        )

    ids = {t.id for t in trending + top + seasonal + classics + popular + hero_pool + free_titles}
    ids |= {t.id for t, _ in progress_rows}
    ids |= {t.id for t in because}
    stats = await _stats_map(session, sorted(ids))

    def make_row(key: str, label: str, titles: list[Title], subtitle: str | None = None,
                 kind: str = "poster") -> RowOut | None:
        if not titles:
            return None
        return RowOut(
            key=key,
            title=label,
            subtitle=subtitle,
            kind=kind,
            items=[card(t, stats.get(t.id), in_watchlist=t.id in wl) for t in titles],
        )

    rows: list[RowOut] = []
    if progress_rows:
        rows.append(
            RowOut(
                key="continue",
                title="Continue watching",
                subtitle=f"{user.display_name}, pick up where you left off" if user else None,
                kind="continue",
                href="/history",
                items=[
                    card(
                        t,
                        stats.get(t.id),
                        in_watchlist=t.id in wl,
                        progress=round(min(100.0, 100.0 * p.position_seconds / max(p.duration_seconds, 1)), 1),
                    )
                    for t, p in progress_rows
                ],
            )
        )
    if because_seed is not None and because:
        row = make_row(
            "because",
            f"Because you watched {because_seed.title}",
            because,
            subtitle="Same genres, a different story",
        )
        if row:
            rows.append(row.model_copy(update={"href": "/history"}))
    if free_titles:
        rows.append(
            RowOut(
                key="free",
                title="Free to watch now",
                subtitle="Legal free streams in India - ad-supported, no subscription needed",
                kind="poster",
                items=[card(t, stats.get(t.id), in_watchlist=t.id in wl, is_free=True) for t in free_titles],
            )
        )
    for row in (
        make_row("trending", "Trending now", trending, "What everyone is bingeing this week"),
        make_row("top", "Top 10 this week", top, "Ranked by community score", kind="ranked"),
        make_row("seasonal", "New this season", seasonal, "Fall 2026 simulcasts"),
        make_row("classics", "All-time fan favourites", classics),
        make_row("popular", "Because you watch anime", popular),
    ):
        if row:
            rows.append(row)

    if user is not None:
        my_list_rows = await session.execute(
            select(Title).join(WatchlistItem, WatchlistItem.title_id == Title.id)
            .where(WatchlistItem.user_id == user.id).order_by(WatchlistItem.created_at.desc()).limit(20)
        )
        my_list = list(my_list_rows.scalars())
        row = make_row("mylist", "My list", my_list, "Saved for later")
        if row:
            rows.append(row)

    providers = await _provider_tiles(session, sorted(ids))

    return HomeOut(
        hero=[card(t, stats.get(t.id), in_watchlist=t.id in wl) for t in hero_pool],
        rows=rows,
        live=manager.stats(),
        providers=providers,
    )


@router.get("/search", response_model=list[TitleCard])
async def search(
    q: str = Query("", max_length=80),
    genre: str | None = None,
    free: bool = False,
    limit: int = Query(40, ge=1, le=60),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    stmt = select(Title)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Title.title.ilike(like), Title.title_romaji.ilike(like), Title.title_native.ilike(like))
        )
    if genre:
        stmt = stmt.where(Title.genres.contains([genre]))
    if free:
        stmt = stmt.where(free_exists())
    # offset is here so the whole catalogue can be walked 60 at a time; the
    # evals measure retrieval over everything, not over the first page.
    stmt = stmt.order_by(Title.popularity.desc().nullslast()).offset(offset).limit(limit)
    titles = list((await session.execute(stmt)).scalars())
    stats = await _stats_map(session, [t.id for t in titles])
    wl = await _watchlist_ids(session, user)
    free_ids = {r[0] for r in (await session.execute(select(WatchOffer.title_id).where(
        WatchOffer.title_id.in_([t.id for t in titles] or [0]),
        WatchOffer.region == "IN",
        WatchOffer.monetization.in_(FREE_TYPES),
    ))).all()}
    return [card(t, stats.get(t.id), in_watchlist=t.id in wl, is_free=t.id in free_ids) for t in titles]


COLLECTION_NOTE = (
    "In release order, worked out from the titles the catalogue holds. A franchise "
    "can have a different ideal viewing order; this is the one the release dates give."
)


@router.get("/collections", response_model=CollectionsOut)
async def collections_landing(session: AsyncSession = Depends(get_session)):
    """Every franchise in the catalogue with two or more titles.

    A collection is derived from the titles (see app/collections.py), not stored,
    so the page always matches the catalogue rather than a list someone forgot
    to update.
    """
    titles = list((await session.execute(select(Title))).scalars())
    collections = collection_index.build(titles)
    return CollectionsOut(
        total=len(collections),
        items=[
            CollectionCard(
                key=collection.key,
                title=collection.title,
                count=len(collection.titles),
                year_label=collection.year_label,
                poster=media_url(collection.titles[0].poster),
                banner=media_url(collection.titles[0].banner or collection.titles[0].poster),
                preview=[title.title for title in collection.titles[:2]],
            )
            for collection in collections
        ],
    )


@router.get("/collections/{key}", response_model=CollectionOut)
async def collection_page(
    key: str,
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    """One franchise, in release order."""
    titles = list((await session.execute(select(Title))).scalars())
    collection = collection_index.find(titles, key)
    if collection is None:
        raise HTTPException(404, "No such collection")

    stats = await _stats_map(session, [title.id for title in collection.titles])
    watchlist = await _watchlist_ids(session, user)
    return CollectionOut(
        key=collection.key,
        title=collection.title,
        count=len(collection.titles),
        year_label=collection.year_label,
        note=COLLECTION_NOTE,
        items=[card(t, stats.get(t.id), in_watchlist=t.id in watchlist) for t in collection.titles],
    )


async def _provider_tiles(session: AsyncSession, ids: list[int]) -> list[RailProviderOut]:
    """The streaming services carrying the titles on one landing.

    JustWatch lists a provider once per quality tier, so the count is distinct
    titles rather than offer rows - otherwise "4K" would inflate a service.
    """
    if not ids:
        return []
    counted = func.count(func.distinct(WatchOffer.title_id))
    rows = await session.execute(
        select(WatchOffer.provider, WatchOffer.provider_key, func.min(WatchOffer.icon), counted)
        .where(WatchOffer.title_id.in_(ids), WatchOffer.region == "IN")
        .group_by(WatchOffer.provider, WatchOffer.provider_key)
        .order_by(counted.desc())
        .limit(rails.PROVIDER_TILES)
    )
    return [
        RailProviderOut(provider=provider, provider_key=key, icon=icon, count=count)
        for provider, key, icon, count in rows.all()
    ]


@router.get("/rail/{kind}", response_model=RailOut)
async def rail_landing(
    kind: str,
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    """One rail landing: Movies, Shows or Anime.

    The whole catalogue is read once and the rails are built from it in Python
    (see app/rails.py). A landing with a shelf the catalogue cannot fill simply
    does not carry that shelf, so no page opens on a row of two cards.
    """
    landing = rails.LANDINGS.get(kind)
    if landing is None:
        raise HTTPException(404, "No such landing")

    titles = list((await session.execute(select(Title))).scalars())
    scoped = [title for title in titles if landing.covers(title)]
    top = rails.top_ten(scoped)
    scoped, specs = rails.build_rows(
        landing, titles, rails.RAILS_BY_LANDING[kind], already={title.id for title in top}
    )
    stats = await _stats_map(session, [title.id for title in scoped])
    watchlist = await _watchlist_ids(session, user)
    providers = await _provider_tiles(session, [title.id for title in scoped])

    def cards(members: list[Title]) -> list[TitleCard]:
        return [card(t, stats.get(t.id), in_watchlist=t.id in watchlist) for t in members]

    rows: list[RowOut] = []
    if top:
        rows.append(
            RowOut(
                key="top",
                title=rails.top_label(len(top)),
                subtitle="Ranked by catalogue score",
                kind="ranked",
                items=cards(top),
            )
        )
    for spec, members in specs:
        rows.append(
            RowOut(key=spec.key, title=spec.label, subtitle=spec.tagline, kind="poster", items=cards(members))
        )

    return RailOut(
        key=landing.key,
        label=landing.label,
        tagline=landing.tagline,
        total=len(scoped),
        hero=cards(rails.hero_pool(scoped)),
        providers=providers,
        rows=rows,
    )


# The category rows on /browse. Same shape as the home page rows: a title, a
# one-line reason, and the members. Kept here so the page has no idea what a
# "row" is - it renders whatever the API sends.
BROWSE_ROWS = (
    ("movies", "Movies", "Feature films, start to finish", lambda r: format_matches(r.format, "movies")),
    ("ova", "OVA and ONA", "Side stories and web-only releases", lambda r: (r.format or "") in ("OVA", "ONA")),
    ("shounen", "Shounen", "The biggest audience in the catalogue", lambda r: "Shounen" in (r.demographics or [])),
    ("seinen", "Seinen", "The older, darker end", lambda r: "Seinen" in (r.demographics or [])),
    ("isekai", "Isekai", "Another world, another life", lambda r: "Isekai" in (r.tags or [])),
    ("school", "School life", "Classrooms, clubs and festivals", lambda r: "School" in (r.tags or [])),
    ("super-power", "Super power", "People who can do the impossible", lambda r: "Super Power" in (r.tags or [])),
)


@router.get("/browse", response_model=BrowseOut)
async def browse(
    format: str | None = None,
    demographic: str | None = None,
    genre: str | None = None,
    story: str | None = None,
    free: bool = False,
    provider: str | None = None,
    sort: str = Query("popularity", pattern="^(popularity|score|newest)$"),
    limit: int = Query(60, ge=1, le=120),
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    """Faceted browse: format, demographic, genre and story type, combined.

    Each facet group is counted with every *other* active filter applied, which
    is what makes the number next to a chip mean "how many you would see if you
    picked this one". The catalogue is a few dozen titles, so the counts are
    done in Python from one small read; a catalogue in the thousands would move
    the counting into SQL.
    """
    rows = (
        await session.execute(
            select(
                Title.id,
                Title.format,
                Title.genres,
                Title.demographics,
                Title.tags,
                Title.popularity,
                Title.score,
                Title.year,
            )
        )
    ).all()

    free_ids: set[int] = set()
    if free:
        free_ids = {
            row[0]
            for row in (
                await session.execute(
                    select(WatchOffer.title_id).where(
                        WatchOffer.region == "IN", WatchOffer.monetization.in_(FREE_TYPES)
                    )
                )
            ).all()
        }

    # One service's catalogue: the provider tile on a landing links here.
    provider_ids: set[int] = set()
    provider_label: str | None = None
    if provider:
        provider_rows = (
            await session.execute(
                select(WatchOffer.title_id, WatchOffer.provider).where(
                    WatchOffer.region == "IN", WatchOffer.provider_key == provider
                )
            )
        ).all()
        provider_ids = {title_id for title_id, _ in provider_rows}
        provider_label = provider_rows[0][1] if provider_rows else provider

    wanted = {
        "format": format or "",
        "demographic": demographic or "",
        "genre": genre or "",
        "story": story or "",
    }

    def matches(row, skip: str | None = None) -> bool:
        if wanted["format"] and skip != "format" and not format_matches(row.format, wanted["format"]):
            return False
        if wanted["demographic"] and skip != "demographic" and wanted["demographic"] not in (row.demographics or []):
            return False
        if wanted["genre"] and skip != "genre" and wanted["genre"] not in (row.genres or []):
            return False
        if wanted["story"] and skip != "story" and wanted["story"] not in (row.tags or []):
            return False
        if free and row.id not in free_ids:
            return False
        if provider and row.id not in provider_ids:
            return False
        return True

    groups: list[FacetGroup] = []

    # Format: the entry points. Only formats the catalogue actually has.
    format_counts: dict[str, int] = {}
    for key, label, values in FORMAT_GROUPS:
        count = sum(1 for row in rows if (row.format or "") in values and matches(row, "format"))
        if count:
            format_counts[key] = count
    groups.append(
        FacetGroup(
            key="format",
            label="Format",
            values=[
                FacetValue(value=key, label=label, count=format_counts[key])
                for key, label, _ in FORMAT_GROUPS
                if key in format_counts
            ],
        )
    )

    # Demographic: read off AniList tags, so some titles carry none. That gap is
    # reported rather than hidden.
    demographic_counts = {
        name: sum(1 for row in rows if name in (row.demographics or []) and matches(row, "demographic"))
        for name in DEMOGRAPHIC_TAGS
    }
    groups.append(
        FacetGroup(
            key="demographic",
            label="Audience",
            values=[
                FacetValue(value=name, label=name, count=count)
                for name, count in demographic_counts.items()
                if count
            ],
            untagged=sum(
                1 for row in rows if not (row.demographics or []) and matches(row, "demographic")
            ),
        )
    )

    # Genre: a real AniList field, ordered the way the site has always shown it.
    genre_counts: dict[str, int] = {}
    for row in rows:
        if not matches(row, "genre"):
            continue
        for name in row.genres or []:
            genre_counts[name] = genre_counts.get(name, 0) + 1
    ordered = [name for name in GENRE_ORDER if name in genre_counts]
    ordered += sorted(name for name in genre_counts if name not in GENRE_ORDER)
    groups.append(
        FacetGroup(
            key="genre",
            label="Genre",
            values=[FacetValue(value=name, label=name, count=genre_counts[name]) for name in ordered],
        )
    )

    # Story type: a curated slice of the same tags (isekai, harem, school...).
    story_counts = {
        name: sum(1 for row in rows if name in (row.tags or []) and matches(row, "story"))
        for name in STORY_TAGS
    }
    groups.append(
        FacetGroup(
            key="story",
            label="Story type",
            values=[
                FacetValue(value=name, label=name, count=count)
                for name, count in story_counts.items()
                if count
            ],
        )
    )

    def ordered(subset):
        if sort == "score":
            return sorted(subset, key=lambda row: (float(row.score or 0), row.popularity or 0), reverse=True)
        if sort == "newest":
            return sorted(subset, key=lambda row: (row.year or 0, row.popularity or 0), reverse=True)
        return sorted(subset, key=lambda row: row.popularity or 0, reverse=True)

    matched = ordered([row for row in rows if matches(row)])
    active = any(wanted.values()) or free or bool(provider)

    # The page opens on the home-page shape: a hero and category rows. The flat
    # result list is only used once a filter is chosen, which is also when the
    # facet panel is worth opening.
    hero_rows = matched[:5]
    row_specs = [] if active else [
        (key, label, subtitle, ordered([row for row in rows if test(row)])[:12])
        for key, label, subtitle, test in BROWSE_ROWS
    ]
    row_specs = [spec for spec in row_specs if spec[3]]
    item_rows = matched[:limit] if active else []

    wanted_ids = {row.id for row in hero_rows} | {row.id for row in item_rows}
    for spec in row_specs:
        wanted_ids |= {row.id for row in spec[3]}
    titles = {
        title.id: title
        for title in (await session.execute(select(Title).where(Title.id.in_(list(wanted_ids) or [0])))).scalars()
    }
    stats = await _stats_map(session, list(wanted_ids))
    watchlist = await _watchlist_ids(session, user)

    def cards(members):
        return [
            card(
                titles[row.id],
                stats.get(row.id),
                in_watchlist=row.id in watchlist,
                is_free=row.id in free_ids,
            )
            for row in members
            if row.id in titles
        ]

    return BrowseOut(
        provider_label=provider_label,
        total=len(matched),
        hero=cards(hero_rows),
        rows=[
            RowOut(key=key, title=label, subtitle=subtitle, kind="poster", items=cards(members))
            for key, label, subtitle, members in row_specs
        ],
        items=cards(item_rows),
        groups=groups,
    )


@router.get("/genres", response_model=list[dict])
async def genres(session: AsyncSession = Depends(get_session)):
    rows = await session.execute(select(func.unnest(Title.genres).label("g"), func.count()).group_by("g").order_by(func.count().desc()))
    return [{"genre": g, "count": c} for g, c in rows.all()]


def watch_block(title: Title, region: str) -> WatchBlock:
    """Group offers the way a person thinks about them: what is included, what is
    free, what is free with ads, what costs money."""
    offers = [o for o in title.offers if o.region == region]
    groups: list[ProviderGroup] = []
    for monetization, key, label, note in GROUP_LABELS:
        picked: dict[str, OfferOut] = {}
        best_rank: dict[str, int] = {}
        for offer in offers:
            if offer.monetization != monetization:
                continue
            # JustWatch lists the same provider once per quality tier (SD/HD/4K);
            # a person only wants to see the provider once, at its best quality.
            rank = {"4K": 3, "HD": 2, "SD": 1}.get(offer.presentation or "", 0)
            if offer.provider_key in picked and best_rank[offer.provider_key] >= rank:
                continue
            best_rank[offer.provider_key] = rank
            picked[offer.provider_key] = OfferOut(
                    provider=offer.provider,
                    provider_key=offer.provider_key,
                    icon=offer.icon,
                    monetization=offer.monetization,
                    url=offer.url,
                    price=float(offer.price) if offer.price is not None else None,
                    currency=offer.currency,
                )
        if picked:
            groups.append(
                ProviderGroup(
                    key=key,
                    label=label,
                    note=note,
                    offers=sorted(picked.values(), key=lambda o: o.provider),
                )
            )
    return WatchBlock(
        region=region,
        groups=groups,
        attribution="Streaming availability by JustWatch",
        updated="checked today",
    )


@router.get("/airing", response_model=AiringOut)
async def airing_calendar(
    days: int = Query(7, ge=1, le=30),
    session: AsyncSession = Depends(get_session),
):
    """Which episodes of the catalogue air when, in IST.

    The schedule comes from AniList and is cached for half an hour. Titles that
    have finished, have not started, or have no published schedule are listed
    with that reason instead of being dropped.
    """
    return await airing_schedule.calendar(session, days)


def clean_trailer(value):
    """A trailer id as it should reach the player.

    The importer wrote some ids with a trailing tab, which makes the YouTube
    embed URL invalid and the player silently blank. Trim here so every consumer
    gets an id that works, and return None when there is nothing to play.
    """
    if not isinstance(value, dict):
        return None
    site = str(value.get("site") or "").strip().lower()
    video = str(value.get("id") or "").strip()
    if not site or not video:
        return None
    return {**value, "id": video, "site": site}


@router.get("/titles/{slug}", response_model=TitleDetail)
async def title_detail(
    slug: str,
    region: str = Query("IN", min_length=2, max_length=2),
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    row = await session.execute(
        select(Title)
        .options(selectinload(Title.characters), selectinload(Title.offers))
        .where(Title.slug == slug)
    )
    title = row.scalar_one_or_none()
    if title is None:
        raise HTTPException(404, "Title not found")

    stats = (await session.execute(select(TitleStats).where(TitleStats.title_id == title.id))).scalar_one_or_none()
    my_rating = None
    in_wl = False
    if user is not None:
        my_rating = (
            await session.execute(select(Rating.score).where(Rating.user_id == user.id, Rating.title_id == title.id))
        ).scalar_one_or_none()
        in_wl = (
            await session.execute(
                select(WatchlistItem.title_id).where(
                    WatchlistItem.user_id == user.id, WatchlistItem.title_id == title.id
                )
            )
        ).scalar_one_or_none() is not None

    comments = (
        await session.execute(
            select(Comment).where(Comment.title_id == title.id).order_by(Comment.created_at.desc()).limit(40)
        )
    ).scalars()

    similar_rows = await session.execute(
        select(Title)
        .where(Title.id != title.id, Title.genres.overlap(title.genres or []))
        .order_by(Title.popularity.desc().nullslast())
        .limit(12)
    )
    similar = list(similar_rows.scalars())
    similar_stats = await _stats_map(session, [t.id for t in similar])

    # Which franchise this title belongs to, from the same derivation the
    # collections page uses. One query for the whole catalogue; it is a few
    # dozen rows and it cannot go stale.
    franchise = None
    all_titles = list((await session.execute(select(Title))).scalars())
    for candidate in collection_index.build(all_titles):
        if any(t.id == title.id for t in candidate.titles):
            franchise = CollectionRefOut(
                key=candidate.key, title=candidate.title, count=len(candidate.titles)
            )
            break

    return TitleDetail(
        id=title.id,
        slug=title.slug,
        title=title.title,
        title_romaji=title.title_romaji,
        title_native=title.title_native,
        synopsis=title.synopsis or "",
        poster=media_url(title.poster),
        banner=media_url(title.banner),
        accent=title.accent,
        genres=list(title.genres or []),
        studios=list(title.studios or []),
        score=float(title.score) if title.score is not None else None,
        episodes=title.episodes,
        duration=title.duration,
        status=title.status,
        format=title.format,
        season=title.season,
        year=title.year,
        trailer=clean_trailer(title.trailer),
        rating_avg=float(stats.rating_avg) if stats else 0.0,
        rating_count=stats.rating_count if stats else 0,
        comment_count=stats.comment_count if stats else 0,
        my_rating=my_rating,
        in_watchlist=in_wl,
        characters=[CharacterOut.model_validate(c) for c in title.characters],
        collection=franchise,
        watch=watch_block(title, region),
        comments=[
            CommentOut(id=c.id, body=c.body, created_at=c.created_at, user=UserOut.model_validate(c.user))
            for c in comments
        ],
        similar=[card(t, similar_stats.get(t.id)) for t in similar],
    )
