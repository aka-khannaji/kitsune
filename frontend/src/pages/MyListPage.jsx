// src/pages/MyListPage.jsx
//
// React concepts:
//   useState + useEffect -> load the list once when the page opens
//   useAuth              -> if nobody is signed in, show a prompt instead
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchWatchlist, setWatchlist } from "../api/community";
import { useAuth } from "../hooks/useAuth";

export function MyListPage({ onNeedAuth }) {
  const { user, ready } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setLoading(true);
    fetchWatchlist()
      .then((rows) => {
        if (!cancelled) setItems(rows);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user]);

  async function remove(item) {
    await setWatchlist(item.id, "remove");
    setItems((current) => current.filter((entry) => entry.id !== item.id));
  }

  if (!ready) return <div className="page-loading">Loading…</div>;

  if (!user) {
    return (
      <main className="page-loading">
        <p>Sign in to keep a list.</p>
        <button type="button" className="btn btn--primary" onClick={onNeedAuth}>
          Sign in
        </button>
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

      {!loading && items.length === 0 && (
        <div className="empty">
          <p>Nothing saved yet.</p>
          <p className="muted">Tap + on any poster to keep it here. The list is per account and stored in Postgres.</p>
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
