"""How Kitsune organises the catalogue, and why it is shaped this way.

Everything here was checked against AniList's live GraphQL schema rather than
assumed, because the axes are not the same kind of thing:

  format        a first-class Media field (the MediaFormat enum): TV, TV_SHORT,
                MOVIE, SPECIAL, OVA, ONA, MUSIC. OVA and ONA are formats, not
                genres, so they get their own axis.
  genres        a first-class Media field, a plain list of strings. AniList has
                no "Shounen" genre: its list is Action, Adventure, Comedy,
                Drama, Ecchi, Fantasy, Horror, Mahou Shoujo, Mecha, Music,
                Mystery, Psychological, Romance, Sci-Fi, Slice of Life, Sports,
                Supernatural, Thriller.
  tags          a first-class Media field: MediaTag { name, rank, category,
                isAdult, isGeneralSpoiler }. This is where the demographic
                labels actually live - "Shounen", "Shoujo", "Seinen", "Josei"
                and "Kids" are tags whose category is "Demographic".
  demographics  DOES NOT EXIST. There is no Media.demographics field in
                AniList's schema, so a demographic can only be read off the
                tags, and a title that carries no demographic tag belongs to no
                demographic at all. That gap is real and the browse page says so
                rather than guessing a label.

So the four facets are: format, demographic (from tags), genre (a real field),
and story type (a curated slice of the same tags). They are separate axes on
purpose - a shounen OVA is a format and an audience, not a genre.
"""
from __future__ import annotations

# Format is the MediaFormat enum. "series" folds TV_SHORT in with TV because a
# person browsing wants "series", not a distinction about episode length.
FORMAT_GROUPS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("series", "Series", ("TV", "TV_SHORT")),
    ("movies", "Movies", ("MOVIE",)),
    ("ova", "OVA", ("OVA",)),
    ("ona", "ONA", ("ONA",)),
    ("special", "Special", ("SPECIAL",)),
    ("music", "Music", ("MUSIC",)),
)

FORMAT_BY_KEY = {key: (label, values) for key, label, values in FORMAT_GROUPS}

# Tag names whose AniList category is "Demographic". Order is the order shown.
DEMOGRAPHIC_TAGS: tuple[str, ...] = ("Shounen", "Shoujo", "Seinen", "Josei", "Kids")

# Story-type tags worth browsing by: the ones people actually search for. This
# is a curated slice of AniList's tags, not the whole tag list - the full list
# includes cast, setting and technical tags that make no sense as a browse axis.
STORY_TAGS: tuple[str, ...] = (
    "Isekai",
    "Reincarnation",
    "Time Travel",
    "Harem",
    "Reverse Harem",
    "Video Game",
    "School",
    "Military",
    "Historical",
    "Survival",
    "Super Power",
    "Magic",
    "Martial Arts",
    "Love Triangle",
    "Iyashikei",
)

# AniList's genre list, kept only so the API can order the facet the way the
# site has always shown genres. The counts themselves come from the database.
GENRE_ORDER: tuple[str, ...] = (
    "Action",
    "Adventure",
    "Comedy",
    "Drama",
    "Fantasy",
    "Horror",
    "Mecha",
    "Mahou Shoujo",
    "Music",
    "Mystery",
    "Psychological",
    "Romance",
    "Sci-Fi",
    "Slice of Life",
    "Sports",
    "Supernatural",
    "Thriller",
    "Ecchi",
)


def demographics_from_tags(tags) -> list[str]:
    """Demographic labels carried by a title's AniList tags, in display order.

    `tags` is whatever came back from AniList: MediaTag dicts, tag names, or
    None. Anything unknown is ignored rather than guessed at.
    """
    names = set()
    for tag in tags or []:
        name = tag.get("name") if isinstance(tag, dict) else tag
        if name:
            names.add(str(name))
    return [name for name in DEMOGRAPHIC_TAGS if name in names]


def story_tags_from_tags(tags) -> list[str]:
    """The story-type tags this title carries, in display order."""
    names = set()
    for tag in tags or []:
        name = tag.get("name") if isinstance(tag, dict) else tag
        if name:
            names.add(str(name))
    return [name for name in STORY_TAGS if name in names]


def tag_names(tags) -> list[str]:
    """Every tag name on a title, which is what we store."""
    out = []
    for tag in tags or []:
        name = tag.get("name") if isinstance(tag, dict) else tag
        if name and str(name) not in out:
            out.append(str(name))
    return out


def format_matches(title_format: str | None, key: str | None) -> bool:
    """Does a title's MediaFormat belong to the chosen format facet?"""
    if not key:
        return True
    group = FORMAT_BY_KEY.get(key)
    if group is None:
        return True
    return (title_format or "") in group[1]
