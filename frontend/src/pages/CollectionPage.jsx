// src/pages/CollectionPage.jsx
//
// One franchise, in release order: a numbered grid, so "watch in order" is the
// layout and not just a heading. The note under the title says where the order
// comes from, because a release order is not always the ideal viewing order and
// pretending otherwise would be a claim this data cannot support.
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useDispatch } from "react-redux";
import { LoadingBar } from "../components/LoadingBar";
import { TitleCard } from "../components/TitleCard";
import { fetchCollection } from "../api/catalog";
import { useAuth } from "../hooks/useAuth";
import { toggleWatchlistItem } from "../store/librarySlice";

export function CollectionPage({ onNeedAuth }) {
  const { key } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const { user } = useAuth();
  const dispatch = useDispatch();

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError(null);
    fetchCollection(key)
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [key]);

  function toggleWatchlist(item, inList) {
    if (!user) {
      onNeedAuth();
      return;
    }
    dispatch(toggleWatchlistItem({ titleId: item.id, inList, item }));
  }

  if (error) {
    return (
      <main className="collection-page">
        <header className="page-head">
          <h1>Collection not found</h1>
          <p className="muted">{error}</p>
        </header>
        <Link to="/collections" className="btn btn--primary">
          All collections
        </Link>
      </main>
    );
  }

  if (!data) {
    return (
      <main className="collection-page">
        <LoadingBar active />
        <p className="muted">Loading the collection…</p>
      </main>
    );
  }

  return (
    <main className="collection-page">
      <nav className="collection-page__crumb">
        <Link to="/collections">Watch in order</Link>
        <span aria-hidden="true">/</span>
        <span>{data.title}</span>
      </nav>

      <header className="page-head collection-page__head">
        <div>
          <h1>{data.title}</h1>
          <p className="muted">
            {data.count} {data.count === 1 ? "title" : "titles"} · {data.year_label}
          </p>
        </div>
      </header>

      <p className="collection-page__note">{data.note}</p>

      <ol className="collection-steps">
        {data.items.map((item, index) => (
          <li className="collection-step" key={item.id}>
            <span className="collection-step__number" aria-hidden="true">
              {index + 1}
            </span>
            <TitleCard
              item={item}
              onToggleWatchlist={toggleWatchlist}
              signedIn={Boolean(user)}
            />
          </li>
        ))}
      </ol>
    </main>
  );
}
