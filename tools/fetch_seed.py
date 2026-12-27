"""Build the demo catalogue.

Catalog + artwork: AniList public GraphQL API (no key needed).
Watch offers: JustWatch public GraphQL API (the same JustWatch data TMDB serves
through /watch/providers), region IN.

Output: data/seed.json  (+ data/art/*.jpg posters and banners)
The production importer (app/importers/tmdb.py) writes the same shape from TMDB
when TMDB_API_KEY is present; this script exists so the demo has real data today.
"""
import html
import json
import os
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ART = DATA / "art"
ART.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) KitsunePortfolioDemo/1.0", "Content-Type": "application/json"}


def post(url, payload, tries=3):
    body = json.dumps(payload).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode())
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{url} failed: {last}")


MEDIA_FIELDS = """
id idMal
title { romaji english native }
description(asHtml: false)
coverImage { extraLarge large color }
bannerImage
genres
averageScore meanScore popularity favourites
episodes duration status format
season seasonYear
startDate { year month day }
endDate { year }
studios(isMain: true) { nodes { name } }
trailer { id site }
characters(perPage: 8, sort: [ROLE, RELEVANCE]) {
  edges { role node { name { full } image { large } } voiceActors(language: JAPANESE) { name { full } } }
}
"""

Q = "query($page:Int,$perPage:Int,$sort:[MediaSort],$season:MediaSeason,$year:Int){Page(page:$page,perPage:$perPage){media(type:ANIME,%s sort:$sort,isAdult:false){%s}}}" % ("season:$season,seasonYear:$year," if True else "", MEDIA_FIELDS)


def anilist(sort, season=None, year=None, per_page=24):
    variables = {"page": 1, "perPage": per_page, "sort": sort}
    if season:
        variables["season"] = season
        variables["year"] = year
    d = post("https://graphql.anilist.co", {"query": Q, "variables": variables})
    return d["data"]["Page"]["media"]


JW = """
query Search($country: Country!, $language: Language!, $q: String!) {
  popularTitles(country: $country, first: 4, filter: {searchQuery: $q}) {
    edges { node { ... on MovieOrShow {
      objectId
      content(country: $country, language: $language) { title originalReleaseYear shortDescription }
      offers(country: $country, platform: WEB) {
        monetizationType presentationType
        package { clearName technicalName icon }
        standardWebURL
        retailPrice(language: $language)
        currency
      }
    } } }
  }
}
"""


def justwatch(title, country="IN"):
    d = post("https://apis.justwatch.com/graphql",
             {"query": JW, "variables": {"country": country, "language": "en", "q": title}})
    edges = ((d.get("data") or {}).get("popularTitles") or {}).get("edges") or []
    return [e["node"] for e in edges if e.get("node")]


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def pick_match(nodes, titles, year):
    best, best_score = None, 0.0
    for n in nodes:
        c = n.get("content") or {}
        nt = norm(c.get("title"))
        for t in titles:
            t2 = norm(t)
            if not t2 or not nt:
                continue
            score = 0.0
            if nt == t2:
                score = 1.0
            elif nt.startswith(t2) or t2.startswith(nt):
                score = 0.8
            elif t2 in nt or nt in t2:
                score = 0.6
            if score:
                y = c.get("originalReleaseYear")
                if year and y and abs(int(y) - int(year)) <= 1:
                    score += 0.2
                if score > best_score:
                    best, best_score = n, score
    return best if best_score >= 0.6 else None


def download(url, dest):
    if not url:
        return None
    if dest.exists() and dest.stat().st_size > 4000:
        return dest.name
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
        with urllib.request.urlopen(req, timeout=30) as r:
            b = r.read()
        if len(b) < 3000:
            return None
        dest.write_bytes(b)
        return dest.name
    except Exception as e:  # noqa: BLE001
        print("  ! art fail", url, e)
        return None


SOURCE_LINE = re.compile(r"^\s*\(?\s*sources?\s*:\s*[^)\n]*\)?\s*$", re.IGNORECASE | re.MULTILINE)


def clean_description(d):
    if not d:
        return ""
    t = re.sub(r"<br\s*/?>", "\n", d)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    t = SOURCE_LINE.sub("", t)          # drop "(Source: Crunchyroll)" style lines
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def main():
    print("fetching anilist lists...")
    buckets = {}
    buckets["trending"] = anilist(["TRENDING_DESC"], per_page=26)
    time.sleep(0.8)
    buckets["popular"] = anilist(["POPULARITY_DESC"], per_page=26)
    time.sleep(0.8)
    buckets["top"] = anilist(["SCORE_DESC"], per_page=26)
    time.sleep(0.8)
    buckets["seasonal"] = anilist(["POPULARITY_DESC"], season="FALL", year=2026, per_page=18)
    time.sleep(0.8)
    buckets["classics"] = anilist(["FAVOURITES_DESC"], per_page=18)

    seen = {}
    order = []
    for bucket, items in buckets.items():
        for m in items:
            mid = m["id"]
            if mid not in seen:
                seen[mid] = {"media": m, "buckets": []}
                order.append(mid)
            seen[mid]["buckets"].append(bucket)
    print("unique titles:", len(order))

    out = []
    for i, mid in enumerate(order, 1):
        m = seen[mid]["media"]
        titles = [m["title"].get("english"), m["title"].get("romaji"), m["title"].get("native")]
        titles = [t for t in titles if t]
        year = (m.get("startDate") or {}).get("year") or m.get("seasonYear")
        offers = []
        jw_title = None
        try:
            nodes = justwatch(titles[0])
            if not nodes and len(titles) > 1:
                time.sleep(0.3)
                nodes = justwatch(titles[1])
            node = pick_match(nodes, titles, year)
            if node:
                jw_title = (node.get("content") or {}).get("title")
                for o in node.get("offers") or []:
                    pkg = o.get("package") or {}
                    offers.append({
                        "provider": pkg.get("clearName") or pkg.get("technicalName"),
                        "provider_key": pkg.get("technicalName"),
                        "icon": pkg.get("icon"),
                        "monetization": o.get("monetizationType"),
                        "presentation": o.get("presentationType"),
                        "url": o.get("standardWebURL"),
                        "price": o.get("retailPrice"),
                        "currency": o.get("currency"),
                    })
        except Exception as e:  # noqa: BLE001
            print("  ! jw fail", titles[0], e)
        print(f"{i:>3}/{len(order)} {titles[0][:40]:<40} offers={len(offers)}")

        slug = re.sub(r"[^a-z0-9]+", "-", (titles[0] or str(mid)).lower()).strip("-")[:48] or str(mid)
        poster = download((m.get("coverImage") or {}).get("extraLarge"), ART / f"{mid}-poster.jpg")
        banner = download(m.get("bannerImage"), ART / f"{mid}-banner.jpg")

        chars = []
        for e in ((m.get("characters") or {}).get("edges") or [])[:6]:
            n = e.get("node") or {}
            va = (e.get("voiceActors") or [{}])
            chars.append({
                "name": (n.get("name") or {}).get("full"),
                "image": (n.get("image") or {}).get("large"),
                "role": e.get("role"),
                "voice_actor": (va[0].get("name") or {}).get("full") if va and va[0] else None,
            })

        out.append({
            "source": "anilist",
            "source_id": str(mid),
            "mal_id": m.get("idMal"),
            "slug": slug,
            "title": titles[0],
            "title_romaji": m["title"].get("romaji"),
            "title_native": m["title"].get("native"),
            "synopsis": clean_description(m.get("description")),
            "poster": poster,
            "banner": banner,
            "accent": (m.get("coverImage") or {}).get("color"),
            "genres": m.get("genres") or [],
            "score": (m.get("averageScore") or 0) / 10 if m.get("averageScore") else None,
            "mean_score": (m.get("meanScore") or 0) / 10 if m.get("meanScore") else None,
            "popularity": m.get("popularity"),
            "favourites": m.get("favourites"),
            "episodes": m.get("episodes"),
            "duration": m.get("duration"),
            "status": m.get("status"),
            "format": m.get("format"),
            "season": m.get("season"),
            "year": year,
            "studios": [s["name"] for s in ((m.get("studios") or {}).get("nodes") or [])],
            "trailer": m.get("trailer"),
            "characters": chars,
            "buckets": seen[mid]["buckets"],
            "jw_title": jw_title,
            "offers": offers,
            "region": "IN",
        })
        time.sleep(0.25)

    (DATA / "seed.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    with_offers = sum(1 for t in out if t["offers"])
    print(f"\nwrote {len(out)} titles, {with_offers} with watch offers, posters={len(list(ART.glob('*-poster.jpg')))} banners={len(list(ART.glob('*-banner.jpg')))}")


if __name__ == "__main__":
    main()
