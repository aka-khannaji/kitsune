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
import { searchTitles } from "../api/catalog";
import { TitleCard } from "../components/TitleCard";
import { useAuth } from "../hooks/useAuth";
import { LoadingBar } from "../components/LoadingBar";
import { withViewTransition } from "../hooks/useViewTransition";
import { toggleWatchlistItem } from "../store/librarySlice";

const GENRES = ["Action", "Adventure", "Comedy", "Drama", "Fantasy", "Mystery", "Romance", "Sci-Fi", "Sports", "Supernatural", "Thriller"];

export function SearchPage({ onNeedAuth }) {
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const genre = params.get("genre") || "";
  const freeOnly = params.get("free") === "1";
  const [text, setText] = useState(query);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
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

  return (
    <main className="search-page">
      <LoadingBar active={loading} />
      <form className="search-page__bar" onSubmit={submit}>
        <input value={text} onChange={(event) => setText(event.target.value)} placeholder="Search by title…" />
        <button type="submit" className="btn btn--primary">
          Search
        </button>
      </form>

      <div className="genre-strip">
        {GENRES.map((name) => (
          <button
            key={name}
            type="button"
            className={genre === name ? "chip chip--active" : "chip"}
            onClick={() => setParams({ genre: name })}
          >
            {name}
          </button>
        ))}
        <button
          type="button"
          className={freeOnly ? "chip chip--free chip--active" : "chip chip--free"}
          onClick={() => setParams(freeOnly ? {} : { free: "1" })}
        >
          ▶ Free to watch
        </button>
        {(genre || freeOnly) && (
          <button type="button" className="chip chip--clear" onClick={() => setParams({})}>
            Clear
          </button>
        )}
      </div>

      <header className="page-head search-page__head">
        <h1>Search</h1>
        <p className="muted search-page__count" role="status">
          {loading
            ? "Searching…"
            : results.length === 0
              ? query
                ? `Nothing matches “${query}”`
                : "Nothing matches those filters"
              : `${results.length} ${results.length === 1 ? "title" : "titles"}${genre ? ` in ${genre}` : ""}${freeOnly ? " free to watch" : ""}${query ? ` matching “${query}”` : ""}`}
        </p>
      </header>

      {!loading && results.length === 0 ? (
        <div className="search-empty">
          <p>Try a different spelling, or start from a genre instead:</p>
          <div className="search-empty__genres">
            {["Action", "Comedy", "Drama", "Fantasy", "Romance", "Sci-Fi"].map((name) => (
              <button
                key={name}
                type="button"
                className="chip"
                onClick={() => {
                  setText("");
                  withViewTransition(() => setParams({ genre: name }));
                }}
              >
                {name}
              </button>
            ))}
          </div>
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
        <div className="grid">
          {results.map((item) => (
            <TitleCard key={item.id} item={item} onToggleWatchlist={toggleWatchlist} signedIn={Boolean(user)} />
          ))}
        </div>
      )}
    </main>
  );
}
