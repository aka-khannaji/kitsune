// src/pages/SearchPage.jsx
//
// React concepts:
//   useSearchParams -> read ?q= and ?genre= from the URL
//   useState        -> the text in the box and the results
//   useEffect       -> fetch when the query changes, with a 250ms debounce so we
//                      do not fire a request per keystroke
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { searchTitles } from "../api/catalog";
import { TitleCard } from "../components/TitleCard";
import { useAuth } from "../hooks/useAuth";
import { setWatchlist } from "../api/community";
import { LoadingBar } from "../components/LoadingBar";
import { withViewTransition } from "../hooks/useViewTransition";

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

  async function toggleWatchlist(item) {
    if (!user) {
      onNeedAuth();
      return;
    }
    const result = await setWatchlist(item.id, item.in_watchlist ? "remove" : "add");
    setResults((current) =>
      current.map((entry) => (entry.id === item.id ? { ...entry, in_watchlist: result.in_watchlist } : entry))
    );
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

      <p className="muted search-page__count">
        {loading
          ? "Searching…"
          : `${results.length} titles${genre ? ` in ${genre}` : ""}${freeOnly ? " free to watch" : ""}${query ? ` for "${query}"` : ""}`}
      </p>

      <div className="grid">
        {results.map((item) => (
          <TitleCard key={item.id} item={item} onToggleWatchlist={toggleWatchlist} signedIn={Boolean(user)} />
        ))}
      </div>
    </main>
  );
}
