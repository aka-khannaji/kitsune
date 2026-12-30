# Kitsune walkthrough — video script (Hinglish, ~13 minutes)

Tutor-style, code-level. Screen recording of the actual repo, cursor moving to the real files.
Speak Hinglish the way you'd explain to a friend who codes. Keep it calm, no hype.

Recording order matches the running order below. Total target 13 minutes; each block has a
budget so the whole thing doesn't drift.

---

## 0:00 – 0:45 · Opening

**[Screen: repo root, `ls` output visible]**

"Chalo, Kitsune ka code chal ke dekhte hain — poora, upar se neeche. Ye ek anime catalogue
site hai: browse karo, rating do, comments karo, aur 'Ask Kitsune' se plain English mein poochho
ki kya dekhna chahiye. Do hisse hain — `backend/` Python FastAPI, aur `frontend/` React.

Ek baat pehle hi clear kar deta hoon: ye ek hi service hai. Backend hi built frontend ko serve
karta hai. Do alag deployments nahi hain, isliye CORS ka drama bhi nahi hai — same origin."

---

## 0:45 – 2:15 · Repo ka naksha

**[Screen: `ls` in repo root, then `ls backend/app`]**

"Root pe paanch cheezein matter karti hain:

- `backend/` — Python API, database, AI pipeline
- `frontend/` — React app, Vite se build hota hai
- `data/` — seed data, posters, banners
- `docs/` — architecture notes
- `docker-compose.yml` — local Postgres + app ek saath

Ab `backend/app` kholo. Yahan har file ka ek kaam hai, aur naam se hi pata chal jaata hai:
`main.py` entry point, `models.py` database tables, `routers/` HTTP endpoints, `assistant.py`
AI wala hissa, `rails.py` aur `collections.py` catalogue ki shelves, `security.py` login,
`guard.py` gaali-galoch ka filter, `realtime.py` websocket."

---

## 2:15 – 4:30 · Entry points

**[Screen: `backend/app/main.py`, scroll slowly]**

"Do entry points hain — ek server ka, ek browser ka.

**Server:** `main.py`. Sabse pehle `lifespan` — line 113 ke aas paas. Ye app start hote hi
`_prepare_database()` chalata hai, jo tables banata hai aur seed karta hai. Iska matlab: fresh
deploy pe bhi site khaali nahi milti.

Uske baad routers register hote hain — line 235 se 240 tak: `auth`, `catalog`, `assistant`,
`community`, `ws`, `leads`. Phir line 245 pe GraphQL mount hota hai `/graphql` pe, aur line 248
pe `/media` — posters aur banners disk se serve hote hain.

Sabse interesting line 450 hai: `@app.get("/{full_path:path}")` — ye SPA catch-all hai. Matlab
`/movie`, `/title/attack-on-titan`, `/search` — koi bhi path jo API nahi hai, wahi `index.html`
return karta hai, aur routing React ke haath mein chali jaati hai.

Ek chhota but important trick line 323 pe hai: `_inject_home_payload`. Server `index.html` mein
home page ka data pehle se daal deta hai, script tag ke andar. Isse pehla paint API call ka
wait nahi karta — LCP ka fayda hai. Frontend usi ko padhta hai, jo main abhi dikhata hoon.

**[Screen: `frontend/src/main.jsx`, then `App.jsx`]**

**Browser:** `main.jsx` React ko mount karta hai. `App.jsx` mein `<Routes>` hai — line 116 se
aage. Home, title page, teen rail pages (`/movie`, `/tv`, `/anime`), history, player, search,
collections, my list.

Do routes `lazy()` se load hote hain — line 41 `TitlePageRoute`, line 45 `PlayerPageRoute`.
Matlab pehla download chhota rehta hai; GraphQL client sirf title page khulne pe aata hai.
`Suspense` fallback tab tak 'Loading…' dikhata hai."

---

## 4:30 – 6:30 · Ek request ka poora safar

**[Screen: browser, home page; then `hooks/useHome.js`]**

"Ab ek request pakad ke chalte hain. Tumne `/` khola.

1. Server ka `spa()` chala, `build_index_html()` ne HTML banaya — aur usme home ka data inline
   daal diya.
2. Browser mein `useHome()` chala. Wo pehle `#kitsune-home` element padhta hai. Data mil gaya?
   To seedha render. Nahi mila? To `/api/catalog/home` pe fetch, do retries ke saath — cold
   database pe pehla request 500 de sakta hai, isliye retry.
3. Backend pe `routers/catalog.py` ka `home()` — line 134 — `build_home()` ko call karta hai
   (line 142). Wahan catalogue se buckets nikalte hain: trending, top, seasonal, classics,
   popular; hero pool banta hai; watchlist aur progress merge hote hain; phir `RowOut` ki list
   return hoti hai.
4. Frontend pe `TitleRow` aur `TitleCard` us list ko render karte hain.

**[Screen: `routers/catalog.py` around title_detail, then `hooks/useTitle.js`]**

Doosra example: title page. Wahan REST nahi, **GraphQL** use hota hai. `useTitle.js` `TITLE_QUERY`
chalata hai, aur `toTitleView()` GraphQL ke camelCase ko page ke snake_case mein badal deta hai —
translation ek hi jagah, isliye page component ko farak nahi padta. Backend pe `graphql_api.py`
ka `title` field REST wale `catalog.title_detail()` ko hi call karta hai. Ek hi logic, do darwaze."

---

## 6:30 – 8:00 · Data model

**[Screen: `backend/app/models.py`, scroll through classes]**

"`models.py` mein 14 tables hain. Naam se hi kahani samajh aati hai:

- `users` — account
- `titles` — har anime: synopsis, genres, studios, score, banner, trailer
- `title_characters` — cast: character, image, role, voice actor
- `watch_offers` — kaun se platform pe available hai
- `title_stats` — rating average, counts (alag table, taaki list query sasti rahe)
- `ratings`, `comments`, `watchlist`, `watch_progress` — user ka apna data
- `assistant_queries` — AI ke answers ka cache
- `anilist_cache` — external API ka cache
- `activity` — live activity feed
- `idempotency_keys` — duplicate POST rokne ke liye
- `leads` — contact form

Do cheezein jo database mein **nahi** hain, aur ye deliberate hai: collections aur rows.
`rails.py` mein `build_rows()` line 202 — har shelf ek recipe hai, function ke roop mein.
`collections.py` franchise nikaalta hai title ke naam se: 'Season 2', 'Final Season', 'Part 2'
hata do, jo bacha wo franchise. `MIN_TITLES = 2` — ek title ki collection nahi banti. Isliye ye
kabhi stale nahi hoti: data badla, shelf khud badal gayi."

---

## 8:00 – 10:30 · AI wala hissa

**[Screen: `routers/assistant.py`, then `assistant.py`]**

"Ab 'Ask Kitsune'. Flow seedha hai, par layers zaroori hain.

Pehle `guard.is_offensive()` — gaali ya abuse ho to model call hi nahi hota, seedha refusal.
Paise aur time dono bachte hain.

Phir `parse_question()` line 308 — question se filters nikalta hai: genre, year, episodes,
mood. Uske baad `find_named_title()` line 389 — agar user ne kisi title ka naam liya hai to
seedha wahi pakad lo.

`retrieve()` line 458 catalogue se 16 candidates laata hai. `build_messages()` line 493 un
candidates ko prompt mein daalta hai — model ko poora database nahi dikhta, sirf shortlist.
Yahi hallucination ka asli ilaaj hai: model chun sakta hai, invent nahi kar sakta.

`provider_chain()` line 196 do OpenAI-compatible providers ka chain banata hai, fallback ke
saath. `cached_answer()` line 665 question ka hash dekhta hai — same sawaal dobara aaya to
cached jawab, quota bachta hai. `_personalise()` line 720 user ke ratings dekh ke picks
adjust karta hai.

**[Screen: `retrieval.py`, then `embeddings.py`]**

Aur ek doosra raasta bhi hai: `retrieval.py`. `understand()` line 209 question ko structure
mein todta hai, `search()` line 446 rule-based scoring karta hai, `grounding()` line 544
batata hai ki har pick kyun aaya. Ye bina model ke chalta hai — sasta, predictable, aur offline
bhi kaam karta hai. `embeddings.py` aur `vector_store.py` semantic search ke liye hain, jab
shabd match na karein."

---

## 10:30 – 12:15 · Interesting decisions

**[Screen: `pages/PlayerPage.jsx`, then `components/ProviderRow.jsx`, `collections.py`]**

"Teen decisions jo main highlight karna chahta hoon.

**Ek:** player page trailer chalata hai, aur page pe saaf likha hai ki ye trailer hai. Koi
'server 1, server 2' strip nahi hai, koi unofficial embed nahi. Ye ek choice hai, accident nahi —
aur UI us choice ke baare mein jhooth nahi bolta.

**Do:** provider row. Pehle service ke naam text mein the. Ab unke official marks hain —
`public/brands` mein, unki apni brand assets se. Ek tile ek service: Crunchyroll aur uska Amazon
channel ek hi tile mein group hote hain, warna row mein same logo do baar dikhta.

**Teen:** sab kuch derived hai, stored nahi. Collections title ke naam se, Top 10 score se, rows
genre aur tags se. Iska matlab: naya title add karo, sab shelves khud update ho jaati hain."

---

## 12:15 – 13:00 · Kahan se shuru karein

**[Screen: `README.md`, `docs/`, `docker-compose.yml`]**

"Local pe chalane ke liye: `docker-compose up`, phir `backend` mein `uvicorn app.main:app`, aur
`frontend` mein `npm run dev`. Seed data `seed.py` se aata hai, aur `importers/tmdb.py` se naye
titles.

Padhna ho to is order mein: `main.py` → `models.py` → `routers/catalog.py` → `assistant.py`.
Bas. Baaki sab in chaar ke aas paas hai."

---

## Recording notes

- Har file pe cursor **actual line** pe le jao jo bol raha hoon — 450, 323, 202, 458, 493.
  Viewer ko dikhna chahiye ki file exist karti hai.
- Screen recording 1080p, editor font 16px se chhota nahi. Dark theme, kyunki site dark hai.
- Har section ke beech 0.5s ka pause — editing mein cut karna aasan hoga.
- Numbers bolne se pehle file mein confirm kar lena (line numbers badal sakte hain). Agar line
  shift ho gayi ho to **naam** bolo, number nahi.
- Pehle 30 second mein hi bata do ki ye kiska code hai aur kya banata hai — hook wahi hai.
