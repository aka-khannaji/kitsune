# Kitsune

A Netflix-style anime catalogue built as a portfolio project: React on the front, FastAPI + PostgreSQL behind it, live comments and ratings over WebSockets, and a real "where to watch" block built from legal streaming data.

![Home page](docs/screenshots/01-home-hero.png)

| | |
|---|---|
| ![Rows](docs/screenshots/02-home-rows.png) | ![Top 10](docs/screenshots/03-home-ranked.png) |
| ![Title page](docs/screenshots/04-title-hero.png) | ![Where to watch](docs/screenshots/05-where-to-watch.png) |
| ![Live comment](docs/screenshots/08-live-update-other-tab.png) | ![Search](docs/screenshots/09-search.png) |

![Trailer overlay](docs/screenshots/11-trailer.png)

The live screenshot is two separate browser profiles: the comment was typed by `meera` in one browser and appeared in `aarav`'s tab with no reload, with the watcher count going 1 → 2 and a lobby toast in the corner.

## What is actually in here

**Catalogue.** 78 real anime titles with posters, banners, synopses, genres, studios, characters and Japanese voice cast. Rows on the home page are real buckets: trending, top 10 by community score, this season, all-time favourites, plus per-user "Continue watching" and "My list".

**Where to watch.** Every title page groups the legal options for India into *Included with a subscription*, *Free*, *Free with ads*, *Rent* and *Buy*, each with the provider's own logo and a deep link to that provider's page. When a title has no legal listing in the region, the block says so and offers nothing else — there is no mirror, torrent or scraped stream anywhere in this project, by design.

**Community.** Accounts, one rating per person per title, comments per title, a watchlist, and a live activity feed. Everything is stored in Postgres, not in the browser.

**Trailers.** 73 of the 78 titles carry a YouTube trailer id from the catalogue; the detail page opens it in a privacy-enhanced `youtube-nocookie.com` embed. Nothing is proxied or hosted here.

**Concurrency.** Ratings, watchlist writes and progress saves are written so that simultaneous requests cannot corrupt the numbers. Details below, with a load test that proves it.

**Real-time.** Comments, rating averages and "N watching" are pushed over WebSockets to every tab on the same title.

## Free to watch

The home page leads with **Free to watch now**: titles that have a legal, ad-supported or free offer in the India region right now, with a green **Free** badge on the poster and a `Free to watch` filter on the browse page (`/search?free=1`).

How it is maintained:

- The list is **not hand-curated**. It is a query over the same `watch_offers` rows the where-to-watch block uses: `EXISTS (SELECT 1 FROM watch_offers WHERE title_id = titles.id AND region = 'IN' AND monetization IN ('FREE','ADS'))`. Today that surfaces Amazon MX Player, MX Player, JioHotstar, Zee5 and Prime Video Free with Ads.
- Availability changes constantly, so the row is only as fresh as the last import. Re-run the importer (`python -m app.importers.tmdb` with a key, or `tools/fetch_seed.py` for the keyless AniList + JustWatch path) and re-seed. Nothing is cached in the frontend.
- A title with no free or ad-supported offer simply does not appear. No fallback, no mirror, no unofficial source.
- **Not yet included:** official YouTube channels that stream anime free (Muse Asia, Ani-One Asia, Crunchyroll India). Their catalogue is not in the availability feed we import, so it needs a hand-kept title -> official video map. When that lands it lives in `data/free_youtube.json` (channel, official URL, date checked) and the row merges it with the JustWatch offers. Until then the row only claims what the imported data proves.

## Visual direction

Charcoal, washi grain, serif display type, a brush-stroke rule under each row heading, orange accent and a chakra-style glow on interactive elements - the hidden-leaf feeling without a single licensed asset, name or logo. Three palettes ship; compare them live by adding `?theme=` to any URL:

| `?theme=leaf` (default) | `?theme=sumi` | `?theme=ember` |
|---|---|---|
| ![leaf](docs/screenshots/theme-leaf.png) | ![sumi](docs/screenshots/theme-sumi.png) | ![ember](docs/screenshots/theme-ember.png) |

## Ask Kitsune: the AI assistant

The search box answers exact titles. "Ask Kitsune" answers the question people actually have: *something dark and psychological under 25 episodes*. You type plain words, it returns 3 to 5 real titles from this catalogue with a one-line reason for each.

It is retrieval-augmented, and that shape is the point:

1. **Understand.** `parse_question()` in `backend/app/assistant.py` reads the sentence with plain string matching - genre words, episode limits ("under 25" means 24), decades, movie vs series, "free", "best", and any title we already know ("like One Piece but shorter"). No model call, so this step is free and predictable.
2. **Retrieve.** One SQL query over `titles` with a `where` clause per understood constraint, ordered by score or popularity, capped at 24 candidates. If the full question matches fewer than 12 titles it drops one constraint at a time (years, then episode count, then genre) and keeps what each attempt found, so a narrow ask still gets an answer - and the page says what it widened.
3. **Ask.** Only those candidates go to the model, as compact lines (`id | title | year | episodes | format | genres | score | synopsis`), with a fixed instruction to reply in JSON: an intro line plus picks with a reason. `reasoning_effort: low`, `max_completion_tokens: 700`, temperature 0.4.
4. **Check.** The reply is parsed, and every pick must match an id that came from the catalogue. An invented id is dropped, never shown. Titles and posters in the answer are read from the database, not from the model's text.
5. **Cache.** The finished answer is stored in `assistant_queries` under a hash of the normalised question, for 7 days. The same question twice costs no quota.

**Provider:** [OpenRouter](https://openrouter.ai), model `openrouter/free` - OpenRouter's own free router, which picks an available free model for the request. No card, no credit, no paid model anywhere in the request, so nothing can be billed: the model field is a single free slug, never a fallback array that could contain a paid entry. OpenRouter's free allowance is **50 requests a day** while the account holds no credit, with its own per-minute limits on top.

**Fallback provider:** [Groq](https://console.groq.com), model `openai/gpt-oss-120b`, also free tier - **10 requests/minute, 100 requests/day, 8,000 tokens/minute, 200,000 tokens/day** as reported by that account's own Limits page. It is only called when OpenRouter is not configured or has refused, and only one provider answers each question. `ASSISTANT_PROVIDER` picks which one leads.

**Guards, all of them visible in the code:**

| Guard | Where | Value |
|---|---|---|
| Daily ceiling | `ASSISTANT_DAILY_LIMIT` | per provider: 40 on OpenRouter (of its free 50), 80 on Groq (of its free 100) |
| Per-browser limit | `TokenBucket` in `app/ratelimit.py` | 4 questions a minute per browser session |
| Question size | `AskIn` schema | 3 to 200 characters |
| Prompt size | `build_messages()` | 24 candidates, 150 characters of synopsis each |
| Reply size | `call_model()` | 700 completion tokens |
| Failover speed | `Provider.timeout_seconds` | OpenRouter 12s, Groq 20s - a slow free model hands over to Groq instead of making the page wait |
| Cache | `assistant_queries` | identical question = no model call, 7 days |

**When the model is not available** - no key configured, quota spent on every provider, a refused request (OpenRouter answers `429` when the free route is saturated), or a reply that matches nothing - the endpoint still answers: `mode: "fallback"` returns the retrieved titles with no reasons and a plain sentence saying the assistant is resting. The page shows the same cards, so nothing looks broken, and browsing works exactly as before.

**Running it locally:** put a key in the environment, never in the repo or the client bundle.

```bash
export OPENROUTER_API_KEY=sk-or-...   # preferred
export GROQ_API_KEY=gsk_...           # used when OpenRouter is absent or refuses
cd backend && PYTHONPATH=. uvicorn app.main:app --reload
```

On Render the same values are environment variables on the service (`OPENROUTER_API_KEY`, `GROQ_API_KEY`, both marked `sync: false` in `render.yaml` so they are set in the dashboard and never committed).

**Files:** `backend/app/assistant.py` (all five steps), `backend/app/routers/assistant.py` (HTTP + rate limit), `backend/app/models.py` → `AssistantQuery` (cache, quota counting, audit), `backend/tests/check_assistant.py` (parser and cache-key checks, runs on bare Python).

## Stack

| Layer | Choice | Why |
|---|---|---|
| API | FastAPI + Pydantic | async endpoints, typed request/response models |
| Database | PostgreSQL 16 + SQLAlchemy 2 (async, asyncpg) | row locks, `ON CONFLICT`, array columns, real transactions |
| Real-time | FastAPI WebSockets + an in-process room hub | one socket per tab, bounded per-client queues |
| Frontend | React 18 + Vite + react-router | plain hooks and plain `fetch`, no state library |
| Images | served from `/media` | posters and banners are downloaded once, so the demo works offline |
| Data | AniList (catalogue) + JustWatch (availability) | both public, no key needed for the demo |
| Data (production path) | TMDB | `app/importers/tmdb.py` writes the same shape when `TMDB_API_KEY` is set |
| AI | OpenRouter free router (`openrouter/free`), Groq free tier as fallback | retrieval first, model only ranks and explains; keys stay server-side |

## Run it

You need Python 3.10+, Node 18+ and a PostgreSQL 16 you can point at.

```bash
# 1. database (docker is the easy way)
docker compose up -d db
export DATABASE_URL=postgresql+asyncpg://kitsune:kitsune@127.0.0.1:5432/kitsune

# 2. API
cd backend
pip install -r requirements.txt
python -m app.seed          # creates the tables and loads the catalogue
uvicorn app.main:app --reload --port 8000

# 3. web
cd ../frontend
npm install
npm run dev                 # http://127.0.0.1:5173
```

No Docker and no Postgres install? The demo can start its own bundled Postgres:

```bash
pip install pgserver
python ../scripts/dev_db.py            # starts one in /tmp/pgdata
export DATABASE_URL="postgresql+asyncpg://postgres:@/kitsune?host=/tmp/pgdata"
```

**Demo accounts** (seeded, password `kitsune123`): `aarav@kitsune.dev`, `meera@kitsune.dev`, `rohan@kitsune.dev`, `ishaan@kitsune.dev`, `tanvi@kitsune.dev`, `kabir@kitsune.dev`. The sign-in dialog is pre-filled with the first one.

**Using TMDB instead of the demo seed.** Get a key from themoviedb.org, then:

```bash
export TMDB_API_KEY=...
cd backend && python -m app.importers.tmdb --region IN --pages 3
python -m app.seed
```

That rewrites `data/seed.json` from TMDB (`/discover/tv` for Japanese animation, `/tv/{id}` with `watch/providers`) and re-seeds the database. The AniList/JustWatch seed is only there so the project runs for anyone without a key.

## The concurrency work

Four places where a naive version silently breaks, and what this does instead. All four are exercised by `backend/tests/load_test.py`.

**1. Rating aggregates.** A rating is an upsert plus a delta on `title_stats`. Two requests from the same person landing together would each read the old score and each apply "new minus old", so the sum drifts. The fix is a pessimistic lock on that person's rating row (`SELECT ... FOR UPDATE`), then a single `UPDATE` that adds the delta:

```sql
UPDATE title_stats SET
  rating_count = rating_count + :dc,
  rating_sum   = rating_sum   + :ds,
  rating_avg   = ROUND((rating_sum + :ds)::numeric / NULLIF(rating_count + :dc, 0), 2)
WHERE title_id = :t
RETURNING rating_count, rating_sum, rating_avg;
```

Postgres applies that atomically, so there is no read-modify-write on the aggregate at all.

**2. Idempotent watchlist writes.** A double click or a mobile retry sends the same POST twice. With an `Idempotency-Key` header the first request claims the key, writes, and stores its response; duplicates wait for that row and get the stored answer back (`"replayed": true`). One row, one answer.

**3. Comments.** Insert plus `comment_count = comment_count + 1` in the same transaction, so the counter can never disagree with the rows. A per-user token bucket returns `429` with `Retry-After` instead of letting one person flood a title.

**4. Resume points (optimistic locking).** Two devices playing the same show both push progress. The client sends the `updated_at` it last saw; the write only lands if the row still has that value, otherwise the API answers `409` with the current state so the UI can offer "resume from the other device" instead of silently rewinding.

**The load test** (`python tests/load_test.py`) runs five scenarios against a live API:

```
1) 6 users x 12 simultaneous ratings on title 1
     72 requests in 718 ms  status={200: 72}
  [PASS] exact aggregate after concurrent writes: rating_count=6 (expected 6), avg=6.83 (expected 6.83)
2) one user x 30 identical watchlist adds, same Idempotency-Key
  [PASS] one write, one answer: 1 distinct response body, 1 watchlist row
3) 6 users x 15 comments posted at once
  [PASS] no lost comment, counter matches rows: 90 accepted, title_stats.comment_count=93
4) 20 writers push progress with the same expected_updated_at
  [PASS] stale writers rejected: status={200: 1, 409: 19}
5) 20 WebSocket subscribers, 10 comments broadcast
     frames received 200/200  p50=2 ms  p95=4 ms
  [PASS] every subscriber saw every comment: 200 of 200 frames delivered

5/5 scenarios passed
```

## The real-time work

`backend/app/realtime.py` is a room hub: each socket gets a `Client` with its own bounded `asyncio.Queue`. `broadcast()` never awaits and never blocks on a slow reader — if a queue is full the oldest frame is dropped and counted (`frames_dropped` on `/api/health`), so one stalled browser cannot hold up the other nineteen. Presence ("N watching") is just the size of the room set, so it costs no query. The frontend hook `useLiveRoom` opens one socket per tab, joins `title:<id>` and reconnects after 2s if it drops.

## React map: what each file is teaching

The frontend is written to be read, not just run: one component per file, no clever abstractions, and a comment at every meaningful spot naming the concept. If you are learning React, read them in this order.

| File | Concepts demonstrated |
|---|---|
| `src/main.jsx` | `createRoot`, `StrictMode`, wrapping the tree in providers |
| `src/App.jsx` | `useState` for a modal, `<Routes>` / `<Route>`, lifting state up |
| `src/hooks/useAuth.jsx` | `createContext` + `useContext`, a provider component, `useEffect` on mount, custom hook |
| `src/hooks/useHome.js` | `useState`, `useEffect` with a dependency array, loading/error state, cleanup flag |
| `src/hooks/useTitle.js` | the same pattern keyed on a route param |
| `src/hooks/useLiveRoom.js` | `useRef` for a stable callback, `useEffect` owning a WebSocket lifecycle, reconnect + cleanup |
| `src/pages/HomePage.jsx` | consuming a custom hook, `.map` over server data, async event handler |
| `src/pages/TitlePage.jsx` | `useParams`, several `useState` slices, `useEffect` syncing fetched data into state, `useCallback` |
| `src/pages/SearchPage.jsx` | `useSearchParams`, controlled input, debounce inside `useEffect` |
| `src/pages/MyListPage.jsx` | conditional rendering based on auth, optimistic removal from a list |
| `src/pages/AskPage.jsx` | `useSearchParams` driving a fetch, skeleton state, three-way conditional render (loading / answer / fallback notice) |
| `src/hooks/useAskKitsune.js` | a custom hook with a request counter in `useRef` so an older answer cannot overwrite a newer one |
| `src/components/AskPickCard.jsx` | a pure presentational component, no state at all |
| `src/components/AskBand.jsx` | a form that navigates instead of fetching, so the home page stays fast |
| `src/components/NavBar.jsx` | scroll listener in `useEffect`, `NavLink` active styles, `useNavigate` |
| `src/components/HeroBanner.jsx` | `useState` index, `setInterval` in `useEffect` with cleanup, props |
| `src/components/TitleRow.jsx` | `useRef` on a DOM node, calling a DOM method imperatively |
| `src/components/TitleCard.jsx` | hover state, event handlers, props callbacks, conditional class names |
| `src/components/RatingStars.jsx` | hover preview state, click handler, derived values |
| `src/components/CommentForm.jsx` | controlled textarea, async submit with busy + error state |
| `src/components/CommentThread.jsx` | props, `.map` with keys, conditional rendering |
| `src/components/WatchProviders.jsx` | nested `.map`, grouping data the API already shaped |
| `src/components/AuthPanel.jsx` | a form with many fields, mode switching, error handling |
| `src/components/TrailerModal.jsx` | an effect that binds a keyboard listener and locks scroll, cleanup on close |
| `src/components/LiveActivity.jsx` | a global socket, list state with auto-removal timers |
| `src/api/*.js` | plain `fetch`, `async`/`await`, throwing typed errors (no React at all) |
| `src/utils/format.js` | pure functions, easy to unit test |

## API surface

| Method | Path | Notes |
|---|---|---|
| POST | `/api/auth/register`, `/api/auth/login` | PBKDF2 passwords, HS256 bearer token |
| GET | `/api/catalog/home` | hero + all rows for the signed-in user |
| GET | `/api/catalog/search?q=&genre=` | title search |
| GET | `/api/catalog/titles/{slug}?region=IN` | detail, cast, grouped watch offers, comments |
| POST | `/api/community/titles/{id}/rating` | upsert with a locked delta |
| POST | `/api/community/titles/{id}/comments` | rate limited, broadcast to the room |
| POST | `/api/community/watchlist` | accepts `Idempotency-Key` |
| PUT | `/api/community/progress/{id}` | optimistic lock via `expected_updated_at` |
| POST | `/api/assistant/ask` | retrieval + model answer, cached, rate limited, falls back to catalogue-only |
| GET | `/api/assistant/status` | model name and how much of the free daily quota is left |
| WS | `/ws?rooms=title:42,lobby` | comments, rating averages, presence, lobby activity |
| GET | `/api/health` | pool counters and WebSocket frame stats |

## What is deliberately not built

- **No full playback.** Trailers play in a YouTube embed; full episodes are never hosted or proxied - the page links out to the provider.
- **No payments or subscriptions.** The Play button is "where to watch".
- **No email verification or password reset.** Accounts are for the demo.
- **No migrations.** Tables are created on boot; a real deploy would use Alembic.
- **Not multi-region.** Availability is seeded for India only; the API takes a `region` parameter but only `IN` has data.
- **The assistant never bills anything.** It calls a free model slug with no paid fallback entry, so a request cannot become a charge even if the free route is saturated - it returns a refusal instead, and the page falls back to browsing.
- **The assistant is not a chatbot.** It answers one question about what to watch, from this catalogue only, with no memory of earlier questions and no free-form chat. That is the useful scope, and it keeps the free quota intact.
- **Rate limiting is per process.** It uses an in-memory token bucket, so it would need Redis behind more than one API instance.

## Data and attribution

Catalogue metadata and artwork come from [AniList](https://anilist.co) (public GraphQL API). Streaming availability comes from [JustWatch](https://www.justwatch.com) — the same data TMDB serves through `/watch/providers` — for the India region, with every link pointing at the provider's own page. The TMDB importer is included for the production path. Kitsune is a portfolio project and is not affiliated with any studio or streaming platform.
