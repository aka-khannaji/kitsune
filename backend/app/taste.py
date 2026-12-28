"""What one viewer's own ratings say about their taste.

A rating is the only opinion the site actually holds, so it is the only thing
this file uses. Two rules keep it honest:

  * the weight comes from the score - 6 is a little pull, 10 is a strong one,
    and 5 or below pushes away rather than toward;
  * a reason is only ever printed when there is a real overlap to print. A pick
    that shares nothing with a rated title gets no line, not a made-up one.
"""
from __future__ import annotations

from dataclasses import dataclass, field

POSITIVE_FLOOR = 6  # 6 and up counts as "liked"; below that it is an avoid


@dataclass
class TasteProfile:
    rated: list = field(default_factory=list)  # [(Title, score)]
    genres: dict = field(default_factory=dict)  # genre -> weight, liked
    tags: dict = field(default_factory=dict)  # tag -> weight, liked
    avoided: dict = field(default_factory=dict)  # genre or tag -> weight, disliked

    @property
    def has_signal(self) -> bool:
        return bool(self.rated)


def build_profile(rated: list) -> TasteProfile:
    """Fold a viewer's ratings into weighted genres and tags."""
    profile = TasteProfile(rated=list(rated))
    for title, score in profile.rated:
        weight = abs((int(score) - 5) / 5)
        if weight == 0:
            continue
        if int(score) >= POSITIVE_FLOOR:
            for genre in title.genres or []:
                profile.genres[genre] = profile.genres.get(genre, 0.0) + weight
            for tag in title.tags or []:
                profile.tags[tag] = profile.tags.get(tag, 0.0) + weight
        else:
            for genre in title.genres or []:
                profile.avoided[genre] = profile.avoided.get(genre, 0.0) + weight
            for tag in title.tags or []:
                profile.avoided[tag] = profile.avoided.get(tag, 0.0) + weight
    return profile


def top_axes(profile: TasteProfile, limit: int = 5) -> tuple[list[str], list[str]]:
    genres = [name for name, _ in sorted(profile.genres.items(), key=lambda kv: -kv[1])[:limit]]
    tags = [name for name, _ in sorted(profile.tags.items(), key=lambda kv: -kv[1])[:limit]]
    return genres, tags


def overlap_score(genres, tags, profile: TasteProfile) -> float:
    """How much a candidate leans toward what this viewer liked, and away from
    what they did not. Tags are worth a little less than genres because a title
    carries many of them."""
    score = 0.0
    for genre in genres or []:
        score += profile.genres.get(genre, 0.0)
        score -= 0.5 * profile.avoided.get(genre, 0.0)
    for tag in tags or []:
        score += 0.6 * profile.tags.get(tag, 0.0)
        score -= 0.3 * profile.avoided.get(tag, 0.0)
    return round(score, 3)


def best_match(genres, tags, profile: TasteProfile, skip_slug: str | None = None):
    """The liked title this pick has most in common with: (title, score,
    shared genres, shared tags), or None when nothing overlaps. A pick that is
    itself one of the rated titles is skipped, so the line never cites the pick
    back to itself."""
    best = None
    for title, score in profile.rated:
        if int(score) < POSITIVE_FLOOR:
            continue
        if skip_slug and title.slug == skip_slug:
            continue
        shared_genres = [genre for genre in (genres or []) if genre in (title.genres or [])]
        shared_tags = [tag for tag in (tags or []) if tag in (title.tags or [])]
        if not shared_genres and not shared_tags:
            continue
        strength = len(shared_genres) + len(shared_tags)
        if best is None or strength > best[0] or (strength == best[0] and int(score) > best[1][1]):
            best = (strength, (title, int(score), shared_genres, shared_tags))
    return best[1] if best else None


def why_for(genres, tags, profile: TasteProfile, slug: str | None = None) -> str | None:
    """One short, true line about why a pick fits this viewer.

    Three cases, all of them facts: the pick is a title they rated highly, so
    say that; otherwise name the genre or tag it shares with a rated title;
    otherwise no line at all.
    """
    if slug:
        for title, score in profile.rated:
            if title.slug == slug and int(score) >= POSITIVE_FLOOR:
                return f"you rated this {int(score)}"
    match = best_match(genres, tags, profile, skip_slug=slug)
    if match is None:
        return None
    title, score, shared_genres, shared_tags = match
    parts = []
    if shared_genres:
        parts.append(f"{' and '.join(g.lower() for g in shared_genres[:2])} genre")
    if shared_tags:
        parts.append(f"{' and '.join(t.lower() for t in shared_tags[:2])} tags")
    if not parts:
        return None
    return f"you rated {title.title} {score}, same " + " and ".join(parts)


def prompt_block(profile: TasteProfile) -> str:
    """The block the model sees. It states the ratings plainly and tells the
    model what to do with them; the reasons on the cards are computed here, not
    written by the model, so they cannot be invented."""
    if not profile.has_signal:
        return ""
    lines = []
    for title, score in sorted(profile.rated, key=lambda pair: -int(pair[1]))[:10]:
        genres = ", ".join((title.genres or [])[:3])
        lines.append(f"- {title.title}: {int(score)}/10" + (f" ({genres})" if genres else ""))
    genres, tags = top_axes(profile)
    lean = ", ".join(genres) if genres else "nothing yet"
    if tags:
        lean += f"; tags: {', '.join(tags)}"
    return (
        "\n\nThis viewer's own ratings, from their account:\n"
        + "\n".join(lines)
        + f"\nThey lean toward: {lean}."
        + "\nPrefer titles that share those genres or tags with the titles they rated 8 or higher, and stay away "
        "from what they rated 5 or below. Never mention these ratings in the intro."
    )


def rank(titles, profile: TasteProfile) -> list:
    """Stable sort: titles that overlap the profile come first, everything else
    keeps the order it arrived in (popularity). Used to bias retrieval."""
    if not profile.has_signal:
        return list(titles)
    return sorted(
        titles,
        key=lambda title: overlap_score(getattr(title, "genres", None), getattr(title, "tags", None), profile),
        reverse=True,
    )
