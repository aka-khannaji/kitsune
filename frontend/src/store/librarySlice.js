// src/store/librarySlice.js
//
// The one piece of shared state in the app: the signed-in person's watchlist
// and their ratings. Everything else (is a modal open, what is typed in the
// search box) stays in useState inside the component that needs it.
//
// The data comes from the GraphQL endpoint (see the thunks below).
//
// Why a slice at all? The same "is this in my list" flag appears on a card on
// the home page, on a card in search results, on the My list page and on the
// title page. Without a store each page keeps its own copy and they disagree
// until something refetches. With one slice they all read the same value.
//
// Redux Toolkit vocabulary, one line each:
//   createSlice      -> declares the starting state and the plain reducers,
//                       and generates the action functions for them
//   createAsyncThunk -> wraps one async call (a fetch) in three actions:
//                       pending, fulfilled and rejected
//   configureStore   -> builds the store (see ./store.js)
//   useSelector      -> reads one piece of the store inside a component
//   useDispatch      -> gives a component the function that sends an action
import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import {
  CLEAR_RATING_MUTATION,
  RATE_TITLE_MUTATION,
  SET_WATCHLIST_MUTATION,
  WATCHLIST_QUERY,
} from "../graphql/documents";

// The library slice talks to the GraphQL endpoint. It used to call four REST
// routes; the four operations below are the same four writes, and the shape the
// store keeps did not change. Nothing else in the app had to know.
//
// `import("../graphql/client")` is a dynamic import: it returns a promise, and
// Vite puts Apollo in a separate file that is downloaded the first time one of
// these thunks runs. A static import would drag Apollo into the first download.

// The `watchlist` query -> the titles this person saved, newest first.
// Dispatch it when we learn who is signed in (see hooks/useAuth.jsx).
export const loadWatchlist = createAsyncThunk("library/loadWatchlist", async () => {
  const { apolloClient } = await import("../graphql/client");
  const { data } = await apolloClient.query({
    query: WATCHLIST_QUERY,
    fetchPolicy: "network-only", // always fresh: another tab may have changed it
  });
  return data.watchlist;
});

// The `setWatchlist` mutation, with action "add" or "remove".
// `item` is the card's own object, passed along so the store can put a row in
// the list straight away instead of refetching the whole home page.
export const toggleWatchlistItem = createAsyncThunk(
  "library/toggleWatchlistItem",
  async ({ titleId, inList, item }) => {
    const { apolloClient } = await import("../graphql/client");
    const { data } = await apolloClient.mutate({
      mutation: SET_WATCHLIST_MUTATION,
      variables: { titleId, action: inList ? "remove" : "add" },
    });
    return { titleId, inWatchlist: data.setWatchlist.inWatchlist, item };
  }
);

// The `rateTitle` mutation -> the server returns the new average.
export const saveRating = createAsyncThunk("library/saveRating", async ({ titleId, score }) => {
  const { apolloClient } = await import("../graphql/client");
  const { data } = await apolloClient.mutate({
    mutation: RATE_TITLE_MUTATION,
    variables: { titleId, score },
  });
  const result = data.rateTitle;
  return {
    titleId,
    score: result.myRating,
    average: result.ratingAvg,
    count: result.ratingCount,
  };
});

// The `clearRating` mutation -> forget my score for this title.
export const removeRating = createAsyncThunk("library/removeRating", async ({ titleId }) => {
  const { apolloClient } = await import("../graphql/client");
  await apolloClient.mutate({ mutation: CLEAR_RATING_MUTATION, variables: { titleId } });
  return { titleId };
});

const initialState = {
  items: [], // the watchlist rows
  ratings: {}, // { [titleId]: score } for the titles this person rated
  status: "idle", // "idle" | "loading" | "ready" | "failed" - the list fetch
  error: null,
  saving: [], // title ids with a write in flight, so a button can show it
};

const librarySlice = createSlice({
  name: "library",
  initialState,
  reducers: {
    // A title page already receives its own rating and watchlist flag in its
    // response, so it hands them to the store instead of asking for them twice.
    hydrateFromTitle(state, action) {
      const title = action.payload;
      if (title.my_rating) state.ratings[title.id] = title.my_rating;

      const saved = state.items.some((row) => row.id === title.id);
      if (title.in_watchlist && !saved) {
        state.items.unshift({
          id: title.id,
          slug: title.slug,
          title: title.title,
          poster: title.poster,
          year: title.year,
          episodes: title.episodes,
          genres: title.genres,
        });
      }
      if (!title.in_watchlist && saved) {
        state.items = state.items.filter((row) => row.id !== title.id);
      }
    },
    // Signing out must not leave another person's list on screen.
    clearLibrary() {
      return initialState;
    },
  },
  // The async thunks above are handled here: one case per thunk outcome.
  extraReducers: (builder) => {
    builder
      .addCase(loadWatchlist.pending, (state) => {
        state.status = "loading";
        state.error = null;
      })
      .addCase(loadWatchlist.fulfilled, (state, action) => {
        state.status = "ready";
        state.items = action.payload;
      })
      .addCase(loadWatchlist.rejected, (state, action) => {
        state.status = "failed";
        state.error = action.error.message;
      })
      .addCase(toggleWatchlistItem.pending, (state, action) => {
        state.saving.push(action.meta.arg.titleId);
      })
      .addCase(toggleWatchlistItem.fulfilled, (state, action) => {
        const { titleId, inWatchlist, item } = action.payload;
        state.saving = state.saving.filter((id) => id !== titleId);
        if (inWatchlist && item && !state.items.some((row) => row.id === titleId)) {
          state.items.unshift({
            id: titleId,
            slug: item.slug,
            title: item.title,
            poster: item.poster,
            year: item.year,
            episodes: item.episodes,
            genres: item.genres,
          });
        }
        if (!inWatchlist) {
          state.items = state.items.filter((row) => row.id !== titleId);
        }
      })
      .addCase(toggleWatchlistItem.rejected, (state, action) => {
        state.saving = state.saving.filter((id) => id !== action.meta.arg.titleId);
        state.error = action.error.message;
      })
      .addCase(saveRating.fulfilled, (state, action) => {
        state.ratings[action.payload.titleId] = action.payload.score;
      })
      .addCase(removeRating.fulfilled, (state, action) => {
        delete state.ratings[action.payload.titleId];
      });
  },
});

// The two plain reducers become action functions with the same names.
export const { hydrateFromTitle, clearLibrary } = librarySlice.actions;

// Selectors: small functions a component passes to useSelector. Keeping them
// here means a component never has to know the shape of the store.
export const selectWatchlistItems = (state) => state.library.items;
export const selectWatchlistStatus = (state) => state.library.status;
export const selectLibraryError = (state) => state.library.error;
export const selectIsInWatchlist = (titleId) => (state) =>
  state.library.items.some((row) => row.id === titleId);
export const selectMyRating = (titleId) => (state) => state.library.ratings[titleId] ?? null;
export const selectIsSaving = (titleId) => (state) => state.library.saving.includes(titleId);

export default librarySlice.reducer;
