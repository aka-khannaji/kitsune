// src/components/CollectionsRow.jsx
//
// The collections row on the home page, directly under the Top 10, in the place
// the reference puts it. A collection is derived from the titles the catalogue
// already holds (see app/collections.py), so this row cannot list a franchise we
// do not have. Nothing is fetched twice: the page it links to uses the same
// endpoint.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchCollections } from "../api/catalog";

export function CollectionsRow() {
  const [items, setItems] = useState([]);

  useEffect(() => {
    let cancelled = false;
    fetchCollections()
      .then((payload) => {
        if (!cancelled) setItems(payload.items || []);
      })
      // A row that cannot load simply does not appear; the page it links to
      // reports its own errors.
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  if (items.length === 0) return null;

  return (
    <section className="collections-row" aria-labelledby="collections-row-title">
      <div className="row__head row__head--link">
        <h2 id="collections-row-title">
          <Link to="/collections">Collections</Link>
        </h2>
      </div>
      <div className="collections-row__track">
        {items.map((collection) => (
          <Link
            key={collection.key}
            to={`/collection/${collection.key}`}
            className="collection-tile"
          >
            <span className="collection-tile__art">
              {collection.banner ? (
                <img src={collection.banner} alt="" loading="lazy" />
              ) : (
                <span className="collection-tile__blank">{collection.title}</span>
              )}
            </span>
            <span className="collection-tile__label">
              <strong>{collection.title}</strong>
              <small>
                {collection.count} {collection.count === 1 ? "title" : "titles"}
              </small>
            </span>
          </Link>
        ))}
      </div>
    </section>
  );
}
