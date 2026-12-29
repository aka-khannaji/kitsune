// src/components/CollectionStrip.jsx
//
// "More in <franchise>" on a title page, in the place the reference puts it:
// under the cast, above similar titles. The title payload says which franchise
// this title belongs to; the strip fetches that collection's titles in release
// order from the same endpoint the collection page uses.
import { useEffect, useState } from "react";
import { TitleRow } from "./TitleRow";
import { fetchCollection } from "../api/catalog";

export function CollectionStrip({ collection, signedIn, onToggleWatchlist }) {
  const [items, setItems] = useState([]);
  const key = collection?.key;

  useEffect(() => {
    if (!key) return undefined;
    let cancelled = false;
    fetchCollection(key)
      .then((payload) => {
        if (!cancelled) setItems(payload.items || []);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [key]);

  // One title is not a franchise worth a row.
  if (!collection || items.length < 2) return null;

  return (
    <div className="rows rows--tight">
      <TitleRow
        row={{
          key: `collection-${collection.key}`,
          title: `More in ${collection.title}`,
          subtitle: `${collection.count} titles, in release order`,
          kind: "poster",
          items,
        }}
        signedIn={signedIn}
        onToggleWatchlist={onToggleWatchlist}
      />
    </div>
  );
}
