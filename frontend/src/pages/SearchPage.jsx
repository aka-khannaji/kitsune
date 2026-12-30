// src/pages/SearchPage.jsx
//
// React concepts:
//   useSearchParams -> read ?q= and ?genre= from the URL
//   useState        -> the text in the box and the results
//   useEffect       -> fetch when the query changes, with a 250ms debounce so we
//                      do not fire a request per keystroke
import { useEffect, useState } from "react";
import { useDispatch } from "react-redux";
import { Link, useSearchParams } from "react-router-dom";
import { fetchHome, searchTitles } from "../api/catalog";
import { TitleCard } from "../components/TitleCard";
import { useAuth } from "../hooks/useAuth";
import { LoadingBar } from "../components/LoadingBar";
import { withViewTransition } from "../hooks/useViewTransition";
import { toggleWatchlistItem } from "../store/librarySlice";

// The words under the search box. Their page offers a handful of suggestions;
// these are genres, because a genre is something this catalogue can actually
// answer and every one of them filters real titles.
const GENRES = ["Action", "Adventure", "Comedy", "Drama", "Fantasy", "Mystery", "Romance", "Sci-Fi", "Sports", "Supernatural", "Thriller"];

export function SearchPage({ onNeedAuth }) {
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const genre = params.get("genre") || "";
  const freeOnly = params.get("free") === "1";
  const [text, setText] = useState(query);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  // What the page shows before anyone types: the catalogue's trending shelf.
  const [trending, setTrending] = useState([]);
  const { user } = useAuth();
  const dispatch = useDispatch();

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const timer = setTimeout(() => {
      searchTitles(query, genre, freeOnly)
        .then((items) => {
          if (!cancelled) setResults(items);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, genre, freeOnly]);

  // Nothing typed and nothing filtered: the page is a landing, not a result
  // list, so it needs something to show. Trending is the same shelf the home
  // page uses, so the two cannot disagree.
  const idle = !query && !genre && !freeOnly;

  useEffect(() => {
    if (!idle || trending.length > 0) return undefined;
    let cancelled = false;
    fetchHome()
      .then((payload) => {
        const row = (payload.rows || []).find((entry) => entry.key === "trending");
        if (!cancelled && row) setTrending(row.items || []);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [idle, trending.length]);

  function submit(event) {
    event.preventDefault();
    withViewTransition(() => setParams(text.trim() ? { q: text.trim() } : {}));
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  function clearSearch() {
    setText("");
    withViewTransition(() => setParams({}));
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  function toggleWatchlist(item, inList) {
    if (!user) {
      onNeedAuth();
      return;
    }
    // The card reads its tick from the store, so the results array no longer
    // has to be patched by hand.
    dispatch(toggleWatchlistItem({ titleId: item.id, inList, item }));
  }

  const shown = idle ? trending : results;
  const empty = !loading && shown.length === 0;
  const heading = query
    ? empty
      ? `No results for "${query}"`
      : `Search Results for "${query}"`
    : genre
      ? `${genre} titles`
      : freeOnly
        ? "Free to watch"
        : "Trending Today";

  return (
    <main className="search-page">
      <LoadingBar active={loading} />

      <section className="search-hero">
        <h1 className="search-hero__title">Ready for an adventure?</h1>

        <form className="search-hero__bar" onSubmit={submit} role="search">
          <svg viewBox="0 0 24 24" aria-hidden="true" className="search-hero__icon">
            <circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="1.8" />
            <path d="M16.2 16.2 21 21" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
          <input
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="Search titles, studios, genres"
            aria-label="Search the catalogue"
          />
          {text && (
            <button type="button" className="search-hero__clear" onClick={clearSearch} aria-label="Clear the search">
              ×
            </button>
          )}
        </form>

        <div className="search-hero__chips">
          {GENRES.map((name) => (
            <button
              key={name}
              type="button"
              className={genre === name ? "chip chip--pill chip--active" : "chip chip--pill"}
              onClick={() => {
                setText("");
                withViewTransition(() => setParams(genre === name ? {} : { genre: name }));
              }}
            >
              {name}
            </button>
          ))}
        </div>
      </section>

      <section className="search-results">
        <div className="row__head">
          <h2>{heading}</h2>
          <p className="muted search-results__count" role="status">
            {loading
              ? "Searching…"
              : shown.length > 0
                ? `${shown.length} ${shown.length === 1 ? "title" : "titles"}`
                : ""}
          </p>
        </div>

        {!loading && shown.length === 0 ? (
          <div className="search-empty">
            <p>
              {query || genre
                ? `Nothing in the catalogue matches ${query ? `“${query}”` : `the ${genre} filter`}. Try a different spelling, or start from a genre.`
                : "The catalogue is taking a moment to wake up."}
            </p>
            <div className="search-empty__actions">
              <button type="button" className="btn btn--primary" onClick={clearSearch}>
                Clear the search
              </button>
              <Link to="/browse" className="btn btn--glass">
                Browse everything
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid search-results__grid">
            {shown.map((item) => (
              <TitleCard key={item.id} item={item} onToggleWatchlist={toggleWatchlist} signedIn={Boolean(user)} />
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
