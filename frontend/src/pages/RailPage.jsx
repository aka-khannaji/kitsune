// src/pages/RailPage.jsx
//
// One of the three rail landings: Movies, Shows or Anime. Same component three
// times, because they are the same page with a different shelf list behind them
// (see backend/app/rails.py): a hero, a row of provider tiles, the Top 10, then
// the themed rails.
//
// React concepts:
//   props      -> `kind` decides which landing this is; everything else is data
//   useEffect  -> fetch when the landing changes, cancel on the way out
//   useDispatch -> the watchlist click goes through the same store as every card
import { useEffect, useState } from "react";
import { useDispatch } from "react-redux";
import { HeroBanner } from "../components/HeroBanner";
import { ProviderRow } from "../components/ProviderRow";
import { SkeletonHome } from "../components/SkeletonHome";
import { TitleRow } from "../components/TitleRow";
import { LoadingBar } from "../components/LoadingBar";
import { fetchRail } from "../api/catalog";
import { useAuth } from "../hooks/useAuth";
import { toggleWatchlistItem } from "../store/librarySlice";

export function RailPage({ kind, onNeedAuth }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const { user } = useAuth();
  const dispatch = useDispatch();

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError(null);
    fetchRail(kind)
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [kind, reloadKey]);

  function toggleWatchlist(item, inList) {
    if (!user) {
      onNeedAuth();
      return;
    }
    dispatch(toggleWatchlistItem({ titleId: item.id, inList, item }));
  }

  if (error && !data) {
    return (
      <div className="page-loading">
        <p>The catalogue is taking a moment to wake up.</p>
        <button type="button" className="btn btn--primary" onClick={() => setReloadKey((n) => n + 1)}>
          Try again
        </button>
      </div>
    );
  }

  if (!data) return <SkeletonHome />;

  // A landing whose catalogue is too small to fill its shelves says so instead
  // of showing the same titles under four headings. The shelves themselves are
  // already filtered by the server for exactly this reason.
  const thin = data.rows.length < 4;

  return (
    <main className="rail-page">
      <LoadingBar active={false} />

      <HeroBanner items={data.hero} />

      <header className="rail-page__head">
        <div>
          <h1>{data.label}</h1>
          <p className="rail-page__tagline">{data.tagline}</p>
        </div>
        <span className="pill pill--count">
          {data.total} {data.total === 1 ? "title" : "titles"}
        </span>
      </header>

      <ProviderRow providers={data.providers} />

      <div className="rows">
        {data.rows.map((row) => (
          <TitleRow
            key={row.key}
            row={row}
            onToggleWatchlist={toggleWatchlist}
            signedIn={Boolean(user)}
          />
        ))}
        {thin && (
          <p className="rail-page__note">
            {data.total} {data.total === 1 ? "title" : "titles"} in this part of the catalogue so far.
            The shelves fill out as more titles land - nothing here is padded with a title that
            does not belong.
          </p>
        )}
      </div>
    </main>
  );
}
