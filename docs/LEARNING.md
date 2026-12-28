# Kitsune: how the new code works

Written for reading the code, not for reading about the code. Every line points at a real file and line number in the repo. Read it in this order: Part 1 is the React you already had, Part 2 is Redux, Part 3 is GraphQL.

---

## Part 1 - React (the parts you already use)

**Component.** A function that returns HTML-looking markup (JSX). One file per component, named after it.
Example: `frontend/src/components/TitleCard.jsx:25` - `export function TitleCard({ ... }) { ... }`. It is used like `<TitleCard item={item} />`.

**Props.** The values a parent passes into a component. They are read-only inside the component; the component cannot change them.
Same line, `TitleCard.jsx:25`: `{ item, variant = "poster", rank, onToggleWatchlist, signedIn }` - five props, one with a default.

**State.** A value that belongs to one component and changes while the page is open. `useState` gives you the value and a setter.
`TitleCard.jsx:26` - `const [hovered, setHovered] = useState(false);`. On hover the card calls `setHovered(true)` and React re-renders that card only.

**useEffect.** Code that runs *after* a render, when something it depends on changes. It is where fetching and subscriptions live.
`TitlePage.jsx:53` - runs when `title` changes: copies the title's comments into local state and tells the store what this title's rating and in-list flag are.

**Where things live.** Pages in `src/pages` (one per route), small pieces in `src/components`, shared logic in `src/hooks` (`useTitle`, `useAuth`, `useHome`). A page decides what to show; a hook decides how to get the data; a component decides how one thing looks.

**One new React idea: `lazy`.** `App.jsx:32` - `const TitlePageRoute = lazy(() => import("./pages/TitlePageRoute"))`. React downloads that file the first time someone opens a title, and `<Suspense>` says what to show while it arrives. That is why the home page no longer downloads Apollo.

---

## Part 2 - Redux Toolkit

**Store.** The box that holds the shared state. One file, one reducer entry.
`src/store/store.js:10` - `configureStore({ reducer: { library: libraryReducer } })`.

**Slice.** One section of the box: its starting state, its reducers, and the actions generated from them.
`src/store/librarySlice.js:95` - `createSlice({ name: "library", initialState, reducers, extraReducers })`.
`initialState` (line 87) is the whole shape: `items` (the watchlist), `ratings` (a map of title id to score), `status`, `error`, `saving`.

**Action.** A named event, e.g. "add this title to the list". You do not write action-type constants: `createSlice` generates one function per reducer (`librarySlice.js:176`), and each thunk generates three.

**Reducer.** The function that takes the current state and an action and returns the new state. Two plain ones live in `reducers`:
- `hydrateFromTitle` (`:101`) - the title page hands over its rating and in-list flag so the store does not have to ask again.
- `clearLibrary` (`:122`) - sign-out empties the box, so the next person does not see the last person's list.

**Selector.** A small function that reads one thing out of the store. Components pass it to `useSelector`.
`librarySlice.js:180-185` - `selectIsInWatchlist(titleId)` is the one used most: `TitleCard.jsx:28` and `TitlePage.jsx:49` both call it, which is why one click updates the card, the title page and My list together.

**Thunk.** An async action: the fetch plus the three actions Redux fires around it (`pending`, `fulfilled`, `rejected`).
`librarySlice.js:40` (load the list), `:52` (add/remove a title), `:65` (save a rating), `:81` (clear a rating). The `extraReducers` block at `:127` is where each of those three outcomes changes the state. A component can `await dispatch(saveRating(...)).unwrap()` to get the result back - see `TitlePage.jsx:97`.

**Why the watchlist is in here and a dropdown is not.** The watchlist tick appears on cards on the home page, in search, in browse, on My list and on a title page - five places that share no parent component. Putting it in the store means it is stored once and everyone reads the same value. A dropdown's open/closed state belongs to the dropdown: nothing else cares, so `useState` is correct and Redux would be noise. Rule of thumb: if two components that are not parent and child need the same value, put it in the store; otherwise keep it local.

**See it working.** `TitleCard.jsx:28` reads the tick. `TitlePage.jsx:38` gets `dispatch`, `:59` hydrates, `:97` saves a rating. `MyListPage.jsx` reads the whole list from the store instead of keeping its own copy.

---

## Part 3 - GraphQL

**Schema.** The written-down shape of everything a client may ask for. It is the contract, and it lives in Python.
`backend/app/graphql_api.py` - the types start around line 30 (`TitleCard`, `TitleDetail`, `Comment`, `Airing`, ...), the reads are `class Query` (`:415`), the writes are `class Mutation` (`:543`).

**Resolver.** The function that answers one field of the schema. This is where the real work happens.
`graphql_api.py:479` - `title(slug)` returns the whole title page. `:502` - `watchlist()` returns the signed-in person's list. `:545` - `set_watchlist(...)` writes. Each one calls the same function the REST route calls, so there is only one implementation.

**Query.** A read, written as the shape of the answer you want. Ask for three fields, get three fields.
`frontend/src/graphql/documents.js:26` - `TITLE_QUERY` asks for the header, characters, watch offers, comments and similar titles in one request. The REST version of that page needed one endpoint that grew every time the page did.

**Mutation.** A write. `documents.js:109` add/remove a title, `:118` save a rating, `:129` clear a rating.

**Variables.** Values passed next to the query instead of baked into its text, so the same query text is reused for every title.
`documents.js:28` - `query Title($slug: String!)`, and the caller passes `{ slug }` (`useTitle.js:91`).

**Fragment.** A named list of fields you reuse in more than one query, so a field added in one place appears everywhere.
`documents.js:10` - `fragment CardFields on TitleCard`, used by both the title query and the watchlist query.

**Apollo's cache.** Apollo stores every object it receives by type and id. Open a title, go back, open it again: the second visit paints from the cache immediately and refreshes in the background. That is also why the client is created once in `graphql/client.js:25` and reused.

**The one adapter.** GraphQL answers camelCase (`ratingAvg`); the page was written with snake_case (`rating_avg`). `useTitle.js:19` - `toTitleView` translates in one place, so the page component did not have to change at all. It is wrapped in `useMemo` (`:95`) because the page has an effect that depends on that object.

---

## Read it in twenty minutes

1. `src/store/store.js` - 14 lines, the whole box.
2. `src/store/librarySlice.js` - state, thunks, reducers, selectors. This is the file to understand first.
3. `src/components/TitleCard.jsx` - a component reading one value from the store.
4. `src/pages/TitlePage.jsx` - the busiest page: local state for comments, store for rating and list.
5. `src/graphql/documents.js` - every operation the app sends, in one file.
6. `src/hooks/useTitle.js` - the query plus the translation.
7. `backend/app/graphql_api.py` - `class Query` and `class Mutation` at the bottom; the types above them.

## Three small changes to try (each one teaches a whole concept)

1. **Add a field to GraphQL.** Add `popularity: int | None` to the `TitleCard` type in `graphql_api.py`, fill it in `card_of`, ask for it in `documents.js`, print it on a card. You will have touched schema, resolver, query and component - the whole path.
2. **Add a selector.** In `librarySlice.js`, write `selectSavedCount` and show it in the nav next to "My list". A selector is the smallest unit in Redux, and this one is genuinely useful.
3. **Add a mutation.** "Clear my list" would be a mutation on the server plus a thunk that dispatches it and then empties `state.items`. It shows the full write path with a real reason to exist.
