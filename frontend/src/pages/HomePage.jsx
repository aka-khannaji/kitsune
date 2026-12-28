// src/pages/HomePage.jsx
//
// React concepts:
//   custom hook (useHome)  -> data + loading + error, so this component only
//                             decides what to render
//   useAuth()              -> know whether to allow a watchlist click
//   .map over rows         -> each row is its own component
import { Link } from "react-router-dom";
import { HeroBanner } from "../components/HeroBanner";
import { TitleRow } from "../components/TitleRow";
import { SkeletonHome } from "../components/SkeletonHome";
import { AskBand } from "../components/AskBand";
import { AiringBand } from "../components/AiringBand";
import { useHome } from "../hooks/useHome";
import { useAuth } from "../hooks/useAuth";
import { setWatchlist } from "../api/community";

const GENRES = ["Action", "Adventure", "Comedy", "Drama", "Fantasy", "Mystery", "Romance", "Sci-Fi", "Slice of Life", "Sports", "Supernatural", "Thriller"];

export function HomePage({ onNeedAuth }) {
  const { data, loading, error, reload } = useHome();
  const { user } = useAuth();

  async function toggleWatchlist(item) {
    if (!user) {
      onNeedAuth();
      return;
    }
    await setWatchlist(item.id, item.in_watchlist ? "remove" : "add");
    reload(); // re-fetch so the ✓ state and the "My list" row both update
  }

  // First paint: keep the page's shape with a skeleton instead of a blank flash.
  if (loading && !data) {
    return <SkeletonHome />;
  }

  if (error) {
    return (
      <div className="page-loading">
        <p>Could not load the catalogue: {error}</p>
        <button type="button" className="btn btn--primary" onClick={reload}>
          Try again
        </button>
      </div>
    );
  }

  return (
    <main className="home">
      <HeroBanner items={data.hero} />

      <AskBand />

      <AiringBand />

      <div className="genre-strip">
        {GENRES.map((genre) => (
          <Link key={genre} to={`/search?genre=${encodeURIComponent(genre)}`} className="chip">
            {genre}
          </Link>
        ))}
      </div>

      <div className="rows">
        {data.rows.map((row) => (
          <TitleRow key={row.key} row={row} onToggleWatchlist={toggleWatchlist} signedIn={Boolean(user)} />
        ))}
      </div>
    </main>
  );
}
