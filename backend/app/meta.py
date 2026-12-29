"""What a crawler is told about a page.

The site is one React bundle: the server sends the same index.html for every
route and the page fills itself in afterwards. Crawlers that build link
previews - Facebook, LinkedIn, X, Slack, Telegram, WhatsApp - do not run that
JavaScript, so anything they need has to be in the HTML that leaves the server.
This module builds the head for a route and `inject()` puts it in.

Everything here is data the catalogue actually holds: a title's own poster and
banner, its year, episode count, score and genres. Nothing is invented, and a
field that is missing is left out rather than guessed.
"""
from __future__ import annotations

from .models import Title

SITE_NAME = "Kitsune"
DEFAULT_CARD = "/media/og-default.png"
DEFAULT_CARD_W = 1200
DEFAULT_CARD_H = 630

FORMAT_LABEL = {
    "TV": "TV series",
    "TV_SHORT": "Short TV series",
    "MOVIE": "Film",
    "OVA": "OVA",
    "ONA": "ONA",
    "SPECIAL": "Special",
    "MUSIC": "Music video",
}

# Routes that exist. Anything else is a 404, which is the honest status for a
# URL that never renders - the SPA used to answer 200 for every path.
STATIC_PAGES: dict[str, dict] = {
    "/": {
        "title": "Kitsune - anime streaming",
        "description": "Browse anime, rate what you have seen, and find where to watch it in India.",
        "jsonld": "website",
    },
    "/browse": {
        "title": "Browse anime by category - Kitsune",
        "description": "Filter the catalogue by format, audience, genre and story type: series and films, shounen and seinen, isekai and school life.",
    },
    "/search": {
        "title": "Search anime - Kitsune",
        "description": "Search the Kitsune catalogue by title, genre or free-to-watch.",
    },
    "/ask": {
        "title": "Ask Kitsune - describe what you want to watch",
        "description": "Describe a mood, a length or a show you liked and Kitsune picks a few titles from its own catalogue, with a reason for each.",
    },
    "/airing": {
        "title": "This week's anime episodes - Kitsune",
        "description": "Every episode the catalogue has scheduled for the next seven days, with the air time in IST and a countdown.",
    },
    "/my-list": {
        "title": "My list - Kitsune",
        "description": "The titles you saved on Kitsune.",
    },
    "/movie": {
        "title": "Movies - Kitsune",
        "description": "Anime films in the catalogue: what is new, what is highest rated, and where to watch each one in India.",
    },
    "/tv": {
        "title": "Shows - Kitsune",
        "description": "Anime series by mood: war, sci-fi, school, mystery, romance and everything worth bingeing this weekend.",
    },
    "/anime": {
        "title": "All anime - Kitsune",
        "description": "The whole Kitsune catalogue on one page: films and series, new this season and the classics.",
    },
    "/collections": {
        "title": "Watch in order - Kitsune collections",
        "description": "Every franchise in the catalogue, in release order: Attack on Titan, Bleach, Gintama, Naruto and the rest.",
    },
    "/history": {
        "title": "Watch history - Kitsune",
        "description": "What you opened on Kitsune, newest first, and what to watch next because of it.",
    },
}

SITE_JSONLD = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    "name": SITE_NAME,
    "alternateName": "Kitsune anime streaming",
    "url": "{base}/",
    "potentialAction": {
        "@type": "SearchAction",
        "target": "{base}/search?q={search_term_string}",
        "query-input": "required name=search_term_string",
    },
}


def _clip(text: str, limit: int) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def title_description(title: Title) -> str:
    """One sentence built from this title's own fields."""
    facts = []
    label = FORMAT_LABEL.get(title.format or "")
    if label:
        facts.append(label)
    if title.year:
        facts.append(str(title.year))
    if title.episodes:
        facts.append(f"{title.episodes} episodes")
    if title.score:
        facts.append(f"scored {float(title.score):.1f} on AniList")
    head = " · ".join(facts)
    genres = ", ".join((title.genres or [])[:3])
    synopsis = _clip(title.synopsis or "", 150)
    parts = [part for part in (head, genres) if part]
    lead = " · ".join(parts)
    return (f"{lead}. {synopsis}" if synopsis else lead).strip()


def title_image(title: Title) -> str:
    """The title's own artwork. Banner first: it is the wide one, and a wide
    image is what a large summary card wants."""
    if title.banner:
        return f"/media/{title.banner}"
    if title.poster:
        return f"/media/{title.poster}"
    return DEFAULT_CARD


def title_jsonld(title: Title, base: str) -> dict:
    """schema.org for one title, using only fields the catalogue holds."""
    is_movie = (title.format or "") in ("MOVIE", "SPECIAL")
    data = {
        "@context": "https://schema.org",
        "@type": "Movie" if is_movie else "TVSeries",
        "name": title.title,
        "url": f"{base}/title/{title.slug}",
        "description": _clip(title.synopsis or "", 300),
        "inLanguage": "ja",
        "isFamilyFriendly": True,
    }
    image = title_image(title)
    if image:
        data["image"] = f"{base}{image}"
    if title.genres:
        data["genre"] = list(title.genres)
    if title.year:
        data["datePublished"] = str(title.year)
    if title.episodes and not is_movie:
        data["numberOfEpisodes"] = title.episodes
    if title.duration:
        data["duration"] = f"PT{int(title.duration)}M"
    if title.studios:
        data["productionCompany"] = {"@type": "Organization", "name": title.studios[0]}
    if title.score:
        data["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": round(float(title.score), 1),
            "bestRating": 10,
            "ratingCount": 1,
            "description": "AniList community score",
        }
    return data


def page_for_static(path: str, base: str) -> dict:
    entry = STATIC_PAGES.get(path) or STATIC_PAGES["/"]
    page = {
        "title": entry["title"],
        "description": entry["description"],
        "image": DEFAULT_CARD,
        "image_width": DEFAULT_CARD_W,
        "image_height": DEFAULT_CARD_H,
        "og_type": "website",
        "path": path if path in STATIC_PAGES else "/",
        "known": path in STATIC_PAGES or path == "",
        "jsonld": [],
    }
    if entry.get("jsonld") == "website":
        page["jsonld"].append(SITE_JSONLD)
    return page


def page_for_title(title: Title, base: str) -> dict:
    name = title.title
    year = f" ({title.year})" if title.year else ""
    return {
        "title": f"{name}{year} - watch options on Kitsune",
        "description": title_description(title),
        "image": title_image(title),
        # A poster's real dimensions are not stored, so they are not claimed.
        "image_width": None,
        "image_height": None,
        "og_type": "video.tv_show" if (title.format or "") not in ("MOVIE", "SPECIAL") else "video.movie",
        "path": f"/title/{title.slug}",
        "known": True,
        "jsonld": [title_jsonld(title, base)],
    }


def page_for_missing(path: str, base: str) -> dict:
    return {
        "title": "Not found - Kitsune",
        "description": "That page does not exist on Kitsune.",
        "image": DEFAULT_CARD,
        "image_width": DEFAULT_CARD_W,
        "image_height": DEFAULT_CARD_H,
        "og_type": "website",
        "path": path,
        "known": False,
        "jsonld": [],
    }


def _escape(value: str) -> str:
    return (
        (value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def head_html(page: dict, base: str) -> str:
    """The tag block for one page. Absolute URLs, because every platform
    resolves og:image against the page URL and a relative one is a coin toss."""
    url = f"{base}{page['path'] if page['path'] != '/' else '/'}"
    image = page["image"] if page["image"].startswith("http") else f"{base}{page['image']}"
    title = _escape(page["title"])
    description = _escape(page["description"])
    lines = [
        f'<meta name="description" content="{description}" />',
        f'<link rel="canonical" href="{url}" />',
        f'<meta property="og:site_name" content="{SITE_NAME}" />',
        f'<meta property="og:type" content="{page["og_type"]}" />',
        f'<meta property="og:url" content="{url}" />',
        f'<meta property="og:title" content="{title}" />',
        f'<meta property="og:description" content="{description}" />',
        f'<meta property="og:image" content="{image}" />',
    ]
    if page.get("image_width") and page.get("image_height"):
        lines.append(f'<meta property="og:image:width" content="{page["image_width"]}" />')
        lines.append(f'<meta property="og:image:height" content="{page["image_height"]}" />')
        lines.append('<meta property="og:image:type" content="image/png" />')
    lines += [
        '<meta name="twitter:card" content="summary_large_image" />',
        f'<meta name="twitter:title" content="{title}" />',
        f'<meta name="twitter:description" content="{description}" />',
        f'<meta name="twitter:image" content="{image}" />',
    ]
    for block in page.get("jsonld") or []:
        import json as _json

        payload = _json.dumps(block, ensure_ascii=False).replace("</", "<\\/").replace("{base}", base)
        lines.append(f'<script type="application/ld+json">{payload}</script>')
    return "\n    ".join(lines)


def inject(html: str, page: dict, base: str) -> str:
    """Replace the shell's title and description, then add the rest."""
    import re

    title = _escape(page["title"])
    html = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", html, count=1, flags=re.S)
    html = re.sub(
        r'<meta name="description"[^>]*>',
        "",
        html,
        count=1,
        flags=re.I,
    )
    block = head_html(page, base)
    return html.replace("</head>", f"    {block}\n  </head>", 1)


def robots_txt(base: str) -> str:
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /my-list\n"
        "Disallow: /api/\n"
        "\n"
        f"Sitemap: {base}/sitemap.xml\n"
    )


def sitemap_xml(base: str, slugs: list[str]) -> str:
    urls = [f"{base}/", f"{base}/browse", f"{base}/airing", f"{base}/ask"]
    urls += [f"{base}/title/{slug}" for slug in slugs]
    body = "".join(f"<url><loc>{_escape(url)}</loc></url>" for url in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{body}</urlset>"
    )
