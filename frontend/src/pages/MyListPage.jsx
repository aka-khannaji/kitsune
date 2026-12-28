// src/pages/MyListPage.jsx
//
// React concepts:
//   useSelector  -> the list itself now lives in the Redux store, so this page
//                   and the tick on every card are always the same data
//   useDispatch  -> removing a title sends the same action the cards send
//   useEffect    -> ask for a fresh copy when the page opens
import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import { Link } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import {
  loadWatchlist,
  selectLibraryError,
  selectWatchlistItems,
  selectWatchlistStatus,
  toggleWatchlistItem,
} from "../store/librarySlice";

export function MyListPage({ onNeedAuth }) {
  const { user, ready } = useAuth();
  const dispatch = useDispatch();
  const items = useSelector(selectWatchlistItems);
  const status = useSelector(selectWatchlistStatus);
  const error = useSelector(selectLibraryError);

  // The store may be minutes old if the tab stayed open, so ask for a fresh
  // copy when the page opens. This is the one place that refetches the list.
  useEffect(() => {
    if (user) dispatch(loadWatchlist());
  }, [user, dispatch]);

  const loading = status === "loading";

  function remove(item) {
    dispatch(toggleWatchlistItem({ titleId: item.id, inList: true }));
  }

  if (!ready) return <div className="page-loading">Loading…</div>;

  if (!user) {
    return (
      <main className="search-page">
        <header className="page-head">
          <h1>My list</h1>
        </header>
        <div className="empty">
          <p>My list keeps the titles you want to watch in one place, saved to your account.</p>
          <p className="muted">
            It stays with the account rather than the browser, so signing out and back in does not lose it.
          </p>
          <div className="empty__actions">
            <button type="button" className="btn btn--primary" onClick={onNeedAuth}>
              Sign in
            </button>
            <Link to="/browse" className="btn btn--glass">
              Browse without signing in
            </Link>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="search-page">
      <header className="page-head">
        <h1>My list</h1>
        <p className="muted">{items.length} saved titles</p>
      </header>

      {loading && items.length === 0 && <p className="muted">Loading…</p>}

      {status === "failed" && (
        <div className="empty">
          <p>Could not load your list: {error}</p>
          <button type="button" className="btn btn--primary" onClick={() => dispatch(loadWatchlist())}>
            Try again
          </button>
        </div>
      )}

      {!loading && status !== "failed" && items.length === 0 && (
        <div className="empty">
          <p>Nothing saved yet.</p>
          <p className="muted">Tap + on any poster to keep it here. Your list is saved to your account.</p>
          <Link to="/" className="btn btn--primary">
            Browse the catalogue
          </Link>
        </div>
      )}

      <div className="grid">
        {items.map((item) => (
          <article className="list-card" key={item.id}>
            <Link to={`/title/${item.slug}`}>
              {item.poster ? <img src={item.poster} alt="" loading="lazy" /> : <div className="card__poster-fallback">{item.title}</div>}
            </Link>
            <div className="list-card__body">
              <p className="list-card__title">{item.title}</p>
              <p className="muted">
                {item.year || "—"} · {item.episodes ? `${item.episodes} ep` : "Series"}
              </p>
              <button type="button" className="link-btn" onClick={() => remove(item)}>
                Remove
              </button>
            </div>
          </article>
        ))}
      </div>
    </main>
  );
}
