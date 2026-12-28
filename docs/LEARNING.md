# Kitsune: how the code works

For reading the code, not about it. Every line points at a real file and line number. Read it with the repo open beside you.

Line numbers refer to commits `df36223` (Redux), `55b26ae` (GraphQL) and `9e77357` (lazy title route).

---

## 1. The full lifecycle: URL to pixels

One page load, end to end, in the order it happens. Every step names the file and line.

### 1. The request, and what the server actually sends

This app is not a plain SPA with a static `index.html`. FastAPI serves the built bundle and writes the page head per route before the browser sees it.

1. The browser asks for `/title/jujutsu-kaisen`. Vite built the frontend into `frontend/dist`; `main.py:160` points at that folder and `main.py:165` serves its `/assets`.
2. `main.py:256` is the catch-all route. It is not a static file server: it looks at the path first (`main.py:274` - a `/title/<slug>` path).
3. For a title it loads the row and builds a page description in `meta.py:167` - title, description, Open Graph image, canonical URL.
4. `meta.py:208` renders that description as head tags, including JSON-LD, and `meta.py:243` injects it into the HTML right before `</head>`.
5. The HTML that leaves the server is the built `index.html` with the CSS already inlined (`main.py:167`), that head, and an empty `<div id="root">` (`index.html:100`). A crawler reads a complete head without running any JavaScript; the browser gets the same file and runs the app.
6. Unknown paths get `meta.page_for_missing` and a real 404 status (`main.py:287`), which is why a broken link no longer looks like the home page.

### 2. Bootstrapping: from an empty div to a mounted app

Two things are already on screen before React exists: the HTML head and a plain-HTML shell.

1. `index.html:85` ships a hand-written shell - a fake header and a few skeleton rows - styled inline, so the first paint happens before the bundle parses.
2. `main.jsx:23` creates the root on `#root`. `main.jsx:24` removes the shell on the next frame, once React has painted over it.
3. `main.jsx:26` mounts one tree, outside in: StrictMode, then the Redux Provider (`main.jsx:28`), then BrowserRouter (`main.jsx:29`), then AuthProvider (`main.jsx:30`), then App.
4. Order matters: the router has to be above App because App calls `useLocation`; the store has to be above everything that calls `useSelector`; Apollo is deliberately not here at all.

### 3. Routing: the URL becomes a page component

react-router reads `window.location` once at startup and then listens for history changes. No second request to the server.

1. BrowserRouter (`main.jsx:29`) reads the current URL and subscribes to `pushState`.
2. `App.jsx:95` renders `<Routes>` against `shownLocation`, a copy of the location that lags one cross-fade behind (`App.jsx:65`).
3. `App.jsx:96-110` match the path. Home, Browse, Search, Airing, Ask, My list and the 404 page are imported normally; only the title route is different.
4. `App.jsx:35` declares the title route with `lazy()`, so its code is not in the first download. `App.jsx:99` wraps it in Suspense with a one-line fallback.
5. The first time someone opens a title, React fetches that chunk and, with it, the Apollo chunk. Every later title open is instant.

### 4. Rendering: JSX to pixels

React turns each component into a plain description of the DOM, compares it with the previous description, and writes only the difference.

1. A component returns JSX, which compiles to `React.createElement` calls. That tree is the virtual DOM: plain objects, not real elements.
2. On the very first render of the home page, `useHome` starts with `loading` true (`useHome.js:14`), so `HomePage.jsx:39` returns `<SkeletonHome />` - the page keeps its shape instead of flashing empty.
3. Pages that reload in place show a thin LoadingBar instead: `BrowsePage.jsx:127`, `SearchPage.jsx:67`, and `TitlePage.jsx:133`, which is always active while the query runs.
4. React commits the tree to the real DOM inside `#root`. From here on, every update is a diff against the previous tree, not a rebuild.

### 5. Effects and data: where the first request comes from

Rendering never waits for data. Components paint their loading state, then effects run and the requests go out.

1. `useAuth.jsx:29` runs once: if a token is in localStorage it calls `fetchMe` (`useAuth.jsx:36`) to check the token is still good.
2. `useAuth.jsx:54` watches the user: signed in it dispatches `loadWatchlist`, signed out it dispatches `clearLibrary`, so the store always matches the person.
3. `useHome.js:18` fires the home request through `api/catalog.js`, and `api/client.js:35` attaches the bearer token to every REST call.
4. On a title page the request goes the other way: `useTitle.js:90` runs the GraphQL query, and `graphql/client.js:17` adds the same token through an ApolloLink.
5. The response lands in one of two places: component state for things only that page shows (comments, live stats), or the Redux store for things many components share (the watchlist, ratings).

### 6. Re-render: what actually changes on screen

A state or store change marks the components that read it. React re-renders those, diffs their output, and touches only the nodes that differ.

1. The store change arrives in `librarySlice.js:127`. Every component that called `useSelector` is notified, and `useSelector` re-runs its selector.
2. `TitleCard.jsx:28` selects one boolean: is this title in my list. React re-renders the cards whose boolean changed, and leaves the rest alone.
3. Each re-rendered card returns the same tree as before except for the button: its class, its `aria-label` and its glyph (`TitleCard.jsx:79-90`). Those three attributes are the only DOM writes.
4. That is why clicking one card updates the tick on every card of that title, on every page, with no refetch: one store value, many readers.
5. A list change is the same story one level up: MyListPage reads `selectWatchlistItems`, so the row appears without the page asking the server again.

### 7. Interaction and navigation: click to the next page

A click either changes state on this page or changes the URL. The first is a re-render; the second is a route swap.

1. A state click: `TitleCard.jsx:85` calls the page handler, which dispatches a thunk, and steps 5 and 6 repeat.
2. A navigation click: a `<Link>` pushes a new entry onto history. react-router notifies App, and `App.jsx:68` starts the swap.
3. If the browser supports view transitions and the person has not asked for reduced motion, `App.jsx:77` wraps the swap in `document.startViewTransition` and flushes the new location inside it, which is the cross-fade. Otherwise it sets the location directly.
4. `ScrollToTop.jsx:63` restores a saved position on a back/forward move, and `ScrollToTop.jsx:65` sends a fresh page to the top. Before this, a card click from "More like this" landed halfway down a page the reader had never seen.
5. The outgoing page unmounts. Its cleanup functions run: `useLiveRoom` closes the title WebSocket, timers are cleared, and the Apollo cache keeps the title it just fetched, so coming back is instant.

---

## 2. The file map

Read this to understand the repo's shape without opening anything. "Fetches" means it talks to the API; everything else renders or computes.

### Shell

| File | What it does |
| --- | --- |
| `src/main.jsx` | Mounts React, the router, the Redux Provider and AuthProvider. Apollo is not here on purpose. |
| `src/App.jsx` | Routes, nav bar, tab bar, sign-in modal, and the lazy title route. |

### Pages - one per route, each fetches its own data

| File | What it does |
| --- | --- |
| `pages/HomePage.jsx` | Fetches the home rows (REST): hero, ask band, airing band, genre strip. |
| `pages/TitlePage.jsx` | One title. GraphQL query, comments, rating, watch offers. The busiest file. |
| `pages/TitlePageRoute.jsx` | Twenty lines. Mounts ApolloProvider around TitlePage so Apollo loads only here. |
| `pages/BrowsePage.jsx` | Faceted browsing, filters in the URL, one fetch per change (REST). |
| `pages/SearchPage.jsx` | Search box plus genre filter, debounced 250ms (REST). |
| `pages/AiringPage.jsx` | The weekly schedule with live countdowns (REST). |
| `pages/AskPage.jsx` | Ask Kitsune: streams an answer from the assistant endpoint. |
| `pages/MyListPage.jsx` | Reads the watchlist from the Redux store. No local copy. |
| `pages/NotFoundPage.jsx` | A real 404 screen instead of silently showing the home page. |

### Components - render only, except TitleCard's one store read

| File | What it does |
| --- | --- |
| `components/TitleCard.jsx` | One poster. Reads its own tick from the store, so it is right on every page. |
| `components/TitleRow.jsx` | A row of cards with scroll arrows (`useRef` on the track). |
| `components/HeroBanner.jsx` | The home slider: current slide in state, a 9s timer in an effect. |
| `components/NavBar.jsx` | One header for every page: search, account menu, install button. |
| `components/TabBar.jsx` | Phone navigation, hidden above 860px where the nav links show. |
| `components/RatingStars.jsx` | Five stars, hover preview in local state, calls `onRate(score)`. |
| `components/CommentThread.jsx` | Comments list, empty state, form. Props only. |
| `components/CommentForm.jsx` | Controlled textarea, sending flag, error text. |
| `components/CommentItem.jsx` | One comment: pure rendering plus `relativeTime()`. |
| `components/WatchProviders.jsx` | Groups offers into subscription / free / ads / rent / buy. |
| `components/ProviderTile.jsx` | One provider link. Props and an anchor. |
| `components/CastRow.jsx` | Characters and voice actors, horizontally scrollable. |
| `components/TrailerModal.jsx` | YouTube embed; Escape closes it and page scroll is locked. |
| `components/AuthPanel.jsx` | Sign-in and sign-up form: seven pieces of state, one API call. |
| `components/AiringBand.jsx` | Home page teaser for the airing calendar (fetches REST). |
| `components/AskBand.jsx` | The home ask box; sends the question to `/ask` rather than answering inline. |
| `components/AskExamples.jsx` | Example questions as buttons. Props only. |
| `components/AskPickCard.jsx` | One recommendation from Ask Kitsune. Presentational. |
| `components/SkeletonHome.jsx` | The home page's shape while the first response is in flight. |
| `components/LoadingBar.jsx` | Thin bar under the header, appears only after 180ms so nothing flashes. |
| `components/ScrollToTop.jsx` | A new page starts at the top, including a title-to-title click. |
| `components/OfflineBanner.jsx` | One line while the connection is down. |
| `components/UpdateToast.jsx` | New build waiting: the person taps, the page reloads once. |
| `components/InstallButton.jsx` | Only rendered when the browser says the app can be installed. |
| `components/LiveActivity.jsx` | Toasts for other people rating and commenting, from the WebSocket. |
| `components/Footer.jsx` | Where the data comes from. Static. |

### Hooks - data and browser state

| File | What it does |
| --- | --- |
| `hooks/useAuth.jsx` | Context provider: who is signed in, plus loading the watchlist on sign-in and clearing it on sign-out. |
| `hooks/useTitle.js` | The GraphQL query for one title, plus `toTitleView`, which maps the answer to the page's field names. |
| `hooks/useHome.js` | Home data, loading, error, reload counter (REST). |
| `hooks/useAskKitsune.js` | Streams the assistant answer into state as it arrives. |
| `hooks/useLiveRoom.js` | One WebSocket for the rooms a page needs; keeps the handler fresh without reopening. |
| `hooks/useInstall.js` | The install prompt: can install, already installed, install it. |
| `hooks/useServiceWorker.js` | Registers the worker and reports when a new build is waiting. |
| `hooks/useOnline.js` | Whether the browser thinks it is online. |
| `hooks/useNow.js` | One ticking clock shared by every countdown on the page. |
| `hooks/useViewTransition.js` | Cross-fade helper, and the `prefers-reduced-motion` check. |

### Data layer and utilities

| File | What it does |
| --- | --- |
| `api/client.js` | The fetch wrapper: base URL, bearer token, `ApiError`. Every REST call goes through it. |
| `api/catalog.js` | Catalogue reads: home, title, browse, search, genres, airing. |
| `api/community.js` | Community writes: rating, comment, watchlist. |
| `api/auth.js` | Login, register, me. |
| `api/assistant.js` | Ask Kitsune, including the streaming call. |
| `graphql/client.js` | The Apollo client: HttpLink to `/graphql` plus a link that adds the token. |
| `graphql/documents.js` | Every query, mutation and the shared `CardFields` fragment. |
| `store/store.js` | `configureStore` with one reducer. |
| `store/librarySlice.js` | The watchlist and ratings: four thunks, two reducers, six selectors. |
| `utils/format.js` | Pure helpers: `relativeTime`, `compactNumber`, `initials`. No React. |
| `styles/app.css` | One hand-written stylesheet. No framework, no CSS-in-JS. |

### Backend - Python, one job per file

| File | What it does |
| --- | --- |
| `backend/app/main.py` | The FastAPI app: middleware, routers, and serving the built React app. |
| `backend/app/graphql_api.py` | The GraphQL schema, resolvers and the `/graphql` router. |
| `backend/app/routers/catalog.py` | Home, search, browse, genres, airing, one title. The query logic lives here. |
| `backend/app/routers/community.py` | Ratings, comments, watchlist, progress. The concurrency work lives here. |
| `backend/app/routers/auth.py` | Register, login, me. |
| `backend/app/routers/assistant.py` | Ask Kitsune over HTTP, including the stream. |
| `backend/app/routers/ws.py` | The WebSocket endpoint for rooms. |
| `backend/app/routers/leads.py` | The landing page form: one public write, one guarded read. |
| `backend/app/models.py` | SQLAlchemy tables: titles, users, ratings, comments, watchlist, stats. |
| `backend/app/schemas.py` | Pydantic request and response models for the REST API. |
| `backend/app/security.py` | Password hashing and the bearer token. Stdlib only. |
| `backend/app/db.py` | The async engine, session factory, pool counters. |
| `backend/app/config.py` | Settings from the environment. |
| `backend/app/assistant.py` | Ask Kitsune: catalogue first, language model second. The biggest file. |
| `backend/app/anilist.py` | The AniList client the assistant calls to look outside the catalogue. |
| `backend/app/airing.py` | What airs when, in IST, cached for half an hour. |
| `backend/app/taste.py` | What one viewer's ratings say about their taste. |
| `backend/app/guard.py` | The offensive-language guard in front of Ask Kitsune. |
| `backend/app/meta.py` | Per-route title, Open Graph and JSON-LD for crawlers. |
| `backend/app/realtime.py` | WebSocket fan-out to rooms. |
| `backend/app/ratelimit.py` | One token bucket shared by comments and the assistant. |
| `backend/app/seed.py` | Fills an empty database from `data/seed.json`. |
| `backend/app/taxonomy.py` | How the catalogue is organised: formats, demographics, story tags. |
| `backend/app/taxonomy_sync.py` | Brings an existing titles table up to that taxonomy. |

**Which files import which.** A page imports components, hooks and the store; it never imports another page. Components import only other components and `utils` - except `TitleCard`, which reads one selector. Only hooks and the store import from `api/` and `graphql/`. The backend never imports the frontend.

---

## 3. The parts that carry weight

Not every file. These are the ones where a wrong assumption costs an afternoon.

### TitlePage.jsx

- **Props:** `onNeedAuth`, one function.
- **Local state:** comments, live stats, `trailerOpen`.
- **From the store:** my rating, in-list flag.
- **Runs when:** `slug` changes, or a socket event arrives.

Reads the title with `useTitle(slug)`. An effect copies the response into local state for comments and the live rating numbers, and hands the rating and in-list flag to the store with `hydrateFromTitle`. A second effect sets the tab title. `useLiveRoom` subscribes to `title:<id>`, so another person's comment or rating arrives without a refresh. Rating goes through the store thunk, and `unwrap()` returns the new average to show immediately.

### TitleCard.jsx

- **Props:** `item`, `variant`, `rank`, `onToggleWatchlist`, `signedIn`.
- **Local state:** `hovered`.
- **From the store:** is this title in my list.
- **Runs when:** hover, click, store change.

It renders what the row gave it and fetches nothing. The one exception is the tick: `useSelector(selectIsInWatchlist(item.id))` means a click on any card of that title updates every card of it, on every page, with no refetch. The click calls the parent's handler with `(item, inList)` so the parent never has to guess the current state.

### store/librarySlice.js

- **State:** `items`, `ratings`, `status`, `error`, `saving`.
- **Thunks:** `loadWatchlist`, `toggleWatchlistItem`, `saveRating`, `removeRating`.
- **Reducers:** `hydrateFromTitle`, `clearLibrary`.
- **Selectors:** six; the one used most is `selectIsInWatchlist`.

Each thunk does one GraphQL call and returns its payload. `extraReducers` turns `pending`, `fulfilled` and `rejected` into state changes: pending pushes the title id into `saving` so a button can show work, fulfilled adds or removes the row, rejected records the error. The Apollo client is imported dynamically inside each thunk, which is what keeps Apollo out of the first download.

### graphql/client.js and pages/TitlePageRoute.jsx

- **client.js:** one `ApolloClient`, an `HttpLink` plus a token link.
- **TitlePageRoute:** `ApolloProvider` around `TitlePage`.
- **Loaded when:** the first title page opens.
- **Why:** Apollo is 159 KB; the home page should not pay for it.

`App.jsx` marks the title route with `lazy()`, so React downloads that chunk on demand. The chunk contains `TitlePageRoute`, which mounts `ApolloProvider` with the single shared client. Nothing else in the app is inside that provider, which is why nothing else can accidentally depend on Apollo.

### hooks/useTitle.js

- **Input:** `slug`.
- **Returns:** `title`, `loading`, `error`.
- **Does:** `useQuery` plus `toTitleView`.
- **Tricky part:** the `useMemo`.

The page was written against snake_case field names, so `toTitleView` translates the GraphQL answer once. It is wrapped in `useMemo` because it builds a new object each call, and the page has an effect that depends on that object: without the memo the effect would run on every render and loop.

### hooks/useAuth.jsx

- **Holds:** `user`, `ready`, `signIn`, `signOut`.
- **Effect:** verifies the saved token once.
- **Also does:** loads and clears the store.
- **Runs when:** the user changes.

A context provider, so any component can read who is signed in without prop drilling. The second effect is the bridge to Redux: when a user appears it dispatches `loadWatchlist`, when they leave it dispatches `clearLibrary`, so the next person never sees the last person's list.

### pages/BrowsePage.jsx

- **State:** `data`, `loading`, `sheetOpen`.
- **From the URL:** format, demographic, genre, story, sort.
- **Fetches:** REST, once per filter change.
- **Tricky part:** the URL is the filter state.

`useSearchParams` keeps every filter in the address bar, so a filtered view can be shared and the back button works. The effect depends on those values, which is what refetches. Each facet group arrives with counts computed against the other active filters, so a chip can say how many titles it would leave.

### hooks/useLiveRoom.js

- **Input:** `rooms`, `onEvent`.
- **Holds:** one socket in a ref.
- **Returns:** `connected`.
- **Tricky part:** the handler stays fresh.

The socket is opened once per set of rooms and kept in a ref. The latest `onEvent` is also kept in a ref, so a re-render with a new callback does not reopen the connection. Cleanup closes it on unmount, which is what stops a title page leaving a socket behind.

---

## 4. Two flows, start to finish

### Adding a title to My list

![Flow: tap + on a card, thunk, mutation, resolver, store update, every selector re-renders](diagrams/add-to-list.png)

1. `TitleCard.jsx:85` - the button calls the page's handler with the item and its current state.
2. The page checks sign-in. Signed out, it opens the auth panel instead.
3. `librarySlice.js:52` - `dispatch(toggleWatchlistItem)`. The thunk dynamically imports the Apollo client, so Apollo is fetched only if it is not already loaded.
4. `documents.js:110` - the `setWatchlist` mutation with variables `{titleId, action}`.
5. `graphql_api.py:545` - the resolver calls the same `community.mutate_watchlist` the REST route uses, which writes the row.
6. The response `{titleId, inWatchlist}` comes back to the thunk and becomes the fulfilled payload.
7. `librarySlice.js:127` - `extraReducers` adds or removes the row in `state.library.items`.
8. Every `useSelector` on that list re-renders: the tick on each card of that title, the title page button, the count on My list. Nothing refetches.

### Opening a title page

![Flow: route, lazy chunk, ApolloProvider, query, resolver and cache, mapping, effect, render](diagrams/open-title-page.png)

1. `App.jsx:97` - the route matches `/title/:slug`. The component was declared with `lazy()` at `:35`.
2. The first visit downloads the `TitlePageRoute` chunk and, with it, the Apollo chunk. `Suspense` shows a one-line loading state while that happens.
3. `TitlePageRoute` mounts `ApolloProvider` with the shared client from `graphql/client.js:25`.
4. `useTitle.js:90` - `useQuery` runs `TITLE_QUERY` (`documents.js:26`) with variables `{slug}`.
5. `graphql_api.py:479` - the resolver calls `catalog.title_detail` and returns header, characters, offers, comments and similar in one response.
6. Apollo stores the title in its cache by id. Coming back to the same title paints from the cache first, then refreshes.
7. `useTitle.js:19` - `toTitleView` maps the answer to the field names the page already used; the memo keeps the object stable.
8. `TitlePage.jsx:54` - the effect copies comments and live stats into local state and hands the rating and in-list flag to the store.
9. The page renders, and `useLiveRoom` opens `/ws` for that title so new comments and ratings arrive live.

---

## 5. Read it in twenty minutes

1. `src/store/store.js` - fourteen lines, the whole box.
2. `src/store/librarySlice.js` - state, thunks, reducers, selectors. Understand this one first.
3. `src/components/TitleCard.jsx` - a component reading a single value from the store.
4. `src/pages/TitlePage.jsx` - local state for comments, store for rating and list.
5. `src/graphql/documents.js` - every operation the app sends, in one file.
6. `src/hooks/useTitle.js` - the query plus the one place that translates GraphQL into the page's field names.
7. `backend/app/graphql_api.py` - `class Query` and `class Mutation` at the bottom, the types above them.

### Three changes to learn by doing

1. **Add a field to GraphQL.** `popularity` on `TitleCard` in `graphql_api.py`, filled in `card_of`, asked for in `documents.js`, printed on a card. That touches schema, resolver, query and component.
2. **Add a selector.** `selectSavedCount` in `librarySlice.js`, shown in the nav. A selector is the smallest useful unit in Redux.
3. **Add a mutation.** "Clear my list" on the server plus a thunk that dispatches it and empties `state.items`.

The diagrams are Graphviz sources in `docs/diagrams/*.dot`; regenerate with `dot -Tpng add-to-list.dot -o add-to-list.png`.
