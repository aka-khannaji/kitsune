// src/pages/HomePage.jsx
//
// React concepts:
//   custom hook (useHome)  -> data + loading + error, so this component only
//                             decides what to render
//   useAuth()              -> know whether to allow a watchlist click
//   useDispatch()          -> the watchlist click goes to the Redux store now,
//                             so the card's tick updates without a refetch
import { Link } from "react-router-dom";
import { useDispatch } from "react-redux";
import { HeroBanner } from "../components/HeroBanner";
import { TitleRow } from "../components/TitleRow";
import { SkeletonHome } from "../components/SkeletonHome";
import { AskBand } from "../components/AskBand";
import { ProviderRow } from "../components/ProviderRow";
import { CollectionsRow } from "../components/CollectionsRow";
import { AiringBand } from "../components/AiringBand";
import { useHome } from "../hooks/useHome";
import { useAuth } from "../hooks/useAuth";
import { toggleWatchlistItem } from "../store/librarySlice";

const GENRES = ["Action", "Adventure", "Comedy", "Drama", "Fantasy", "Mystery", "Romance", "Sci-Fi", "Slice of Life", "Sports", "Supernatural", "Thriller"];

export function HomePage({ onNeedAuth }) {
  const { user } = useAuth();
  // `user` goes into the hook so a signed-in visitor gets their own home
  // payload (Continue watching and Because you watched) instead of the
  // signed-out one the HTML was built with.
  const { data, loading, error, reload } = useHome(user?.id || null);
  const dispatch = useDispatch();

  function toggleWatchlist(item, inList) {
    if (!user) {
      onNeedAuth();
      return;
    }
    // One dispatch. The store updates, every card of this title re-renders with
    // the new tick, and the My list page is already correct when you open it.
    dispatch(toggleWatchlistItem({ titleId: item.id, inList, item }));
  }

  // First paint: keep the page's shape with a skeleton instead of a blank flash.
  // A cold catalogue retries twice behind the skeleton, so this also covers the
  // case where the first answer was a 500.
  if (!data && !error) {
    return <SkeletonHome />;
  }

  if (error && !data) {
    return (
      <div className="page-loading">
        <p>The catalogue is taking a moment to wake up.</p>
        <button type="button" className="btn btn--primary" onClick={reload}>
          Try again
        </button>
      </div>
    );
  }

  // The order the reference uses, and the order he confirmed: hero, then the
  // row of services, then the Top 10, then everything else. The Ask band and
  // the genre chips used to sit directly under the hero and pushed all of that
  // below the fold, which is why the two pages read differently even once the
  // geometry matched.
  const topRow = data.rows.find((row) => row.key === "top");
  const restRows = data.rows.filter((row) => row.key !== "top");

  return (
    <main className="home">
      <HeroBanner items={data.hero} />

      <ProviderRow providers={data.providers} label="Browse by Provider" />

      <div className="rows">
        {topRow && (
          <TitleRow row={topRow} onToggleWatchlist={toggleWatchlist} signedIn={Boolean(user)} />
        )}
      </div>

      <CollectionsRow />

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
        {restRows.map((row) => (
          <TitleRow key={row.key} row={row} onToggleWatchlist={toggleWatchlist} signedIn={Boolean(user)} />
        ))}
      </div>
    </main>
  );
}
