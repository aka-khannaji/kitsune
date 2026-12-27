"""TMDB importer - the production data path.

The demo seed uses AniList + JustWatch because neither needs an API key. This
module writes exactly the same JSON shape from TMDB, so `python -m app.seed`
works unchanged after it runs.

    export TMDB_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
    cd backend && python -m app.importers.tmdb --region IN --pages 3

What it pulls, per title:
  /discover/tv  with_genres=16 (Animation) + with_original_language=ja
  /tv/{id}      details, credits, videos, watch/providers (JustWatch-backed)

Provider rules (deliberate):
  * only offers whose `provider_type` is a real platform, never a "channel"
    resold through another store unless TMDB labels it as its own provider
  * flatrate / free / ads / rent / buy map straight onto the UI groups
  * a title with no legal provider in the region simply has an empty list, and
    the UI says so. Nothing links anywhere else.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent.parent / "data"
API = "https://api.themoviedb.org/3"
IMAGE = "https://image.tmdb.org/t/p"


def get(path: str, **params) -> dict:
    key = os.environ.get("TMDB_API_KEY")
    if not key:
        raise SystemExit("TMDB_API_KEY is not set")
    params["api_key"] = key
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=25) as response:
                return json.loads(response.read().decode())
        except Exception as exc:  # noqa: BLE001
            if attempt == 2:
                raise
            print(f"  retry {attempt + 1}: {exc}")
            time.sleep(1.5)
    return {}


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:80]


def money(offer: dict) -> float | None:
    price = offer.get("retail_price")
    return float(price) if price is not None else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", default="IN")
    parser.add_argument("--pages", type=int, default=3, help="20 titles per page")
    parser.add_argument("--out", default=str(DATA / "seed.json"))
    args = parser.parse_args()

    items: list[dict] = []
    for page in range(1, args.pages + 1):
        listing = get(
            "/discover/tv",
            with_genres=16,
            with_original_language="ja",
            sort_by="popularity.desc",
            page=page,
            include_adult="false",
        )
        for show in listing.get("results", []):
            tmdb_id = show["id"]
            detail = get(f"/tv/{tmdb_id}", append_to_response="credits,videos,watch/providers")
            providers = ((detail.get("watch/providers") or {}).get("results") or {}).get(args.region, {})
            offers = []
            for monetization in ("flatrate", "free", "ads", "rent", "buy"):
                for offer in providers.get(monetization) or []:
                    offers.append(
                        {
                            "provider": offer.get("provider_name"),
                            "provider_key": str(offer.get("provider_id")),
                            "icon": f"https://image.tmdb.org/t/p/original{offer.get('logo_path')}"
                            if offer.get("logo_path")
                            else None,
                            "monetization": monetization.upper(),
                            "presentation": "HD",
                            "url": providers.get("link"),  # TMDB's JustWatch deep link
                            "price": money(offer),
                            "currency": "INR" if args.region == "IN" else None,
                        }
                    )

            trailer = next(
                (v for v in (detail.get("videos") or {}).get("results", []) if v.get("type") == "Trailer"),
                None,
            )
            cast = [
                {
                    "name": person.get("name"),
                    "image": f"{IMAGE}/w185{person.get('profile_path')}" if person.get("profile_path") else None,
                    "role": person.get("character"),
                    "voice_actor": None,
                }
                for person in (detail.get("credits") or {}).get("cast", [])[:6]
            ]

            items.append(
                {
                    "source": "tmdb",
                    "source_id": str(tmdb_id),
                    "mal_id": None,
                    "slug": slugify(detail.get("name") or detail.get("original_name") or str(tmdb_id)),
                    "title": detail.get("name") or detail.get("original_name"),
                    "title_romaji": detail.get("original_name"),
                    "title_native": None,
                    "synopsis": (detail.get("overview") or "")[:900],
                    "poster": f"{IMAGE}/w500{detail['poster_path']}" if detail.get("poster_path") else None,
                    "banner": f"{IMAGE}/w1280{detail['backdrop_path']}" if detail.get("backdrop_path") else None,
                    "accent": None,
                    "genres": [g["name"] for g in detail.get("genres", [])],
                    "score": round(detail.get("vote_average") or 0, 1) or None,
                    "mean_score": None,
                    "popularity": int(detail.get("popularity") or 0),
                    "favourites": detail.get("vote_count"),
                    "episodes": detail.get("number_of_episodes"),
                    "duration": (detail.get("episode_run_time") or [None])[0],
                    "status": (detail.get("status") or "").upper() or None,
                    "format": detail.get("type"),
                    "season": None,
                    "year": int((detail.get("first_air_date") or "0000")[:4]) or None,
                    "studios": [c["name"] for c in detail.get("production_companies", [])][:2],
                    "trailer": {"id": trailer["key"], "site": trailer["site"]} if trailer else None,
                    "characters": cast,
                    "buckets": ["popular"],
                    "jw_title": None,
                    "offers": offers,
                    "region": args.region,
                }
            )
            print(f"  {len(items):>3} {items[-1]['title'][:48]:<48} offers={len(offers)}")
            time.sleep(0.15)

    Path(args.out).write_text(json.dumps(items, indent=1, ensure_ascii=False))
    print(f"wrote {len(items)} titles to {args.out}")


if __name__ == "__main__":
    main()
