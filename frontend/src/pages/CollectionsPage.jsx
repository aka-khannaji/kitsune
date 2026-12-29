// src/pages/CollectionsPage.jsx
//
// "Watch in order": every franchise in the catalogue with more than one title.
// A collection is derived from the titles themselves (see app/collections.py),
// so this page cannot go stale: it lists what the catalogue actually holds.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LoadingBar } from "../components/LoadingBar";
import { fetchCollections } from "../api/catalog";

export function CollectionsPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetchCollections()
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main className="collections-page">
      <LoadingBar active={!data && !error} />

      <header className="page-head collections-page__head">
        <div>
          <h1>Watch in order</h1>
          <p className="rail-page__tagline">
            Franchises in the catalogue, in release order. Every collection here is
            worked out from the titles Kitsune actually holds.
          </p>
        </div>
        {data && (
          <span className="pill pill--count">
            {data.total} {data.total === 1 ? "collection" : "collections"}
          </span>
        )}
      </header>

      {error && (
        <div className="empty">
          <p>Could not load the collections: {error}</p>
        </div>
      )}

      <div className="collections-grid">
        {(data?.items || []).map((collection) => (
          <Link to={`/collection/${collection.key}`} className="collection-card" key={collection.key}>
            <span className="collection-card__art">
              {collection.banner ? (
                <img src={collection.banner} alt="" loading="lazy" />
              ) : (
                <span className="collection-card__blank">{collection.title}</span>
              )}
              <span className="collection-card__count">
                {collection.count} {collection.count === 1 ? "title" : "titles"}
              </span>
            </span>
            <span className="collection-card__body">
              <strong>{collection.title}</strong>
              <small>{collection.year_label}</small>
              {collection.preview.length > 0 && (
                <small className="collection-card__preview">{collection.preview.join(" · ")}</small>
              )}
            </span>
          </Link>
        ))}
      </div>
    </main>
  );
}
