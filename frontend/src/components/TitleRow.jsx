// src/components/TitleRow.jsx
//
// React concepts:
//   useRef    -> a handle on the scrolling <div> so the arrow buttons can call
//                scrollBy on it (refs give you the real DOM node)
//   props     -> title, subtitle, items, and the callbacks passed down to cards
import { useRef } from "react";
import { TitleCard } from "./TitleCard";

export function TitleRow({ row, onToggleWatchlist, signedIn }) {
  const trackRef = useRef(null);

  function scroll(direction) {
    const node = trackRef.current;
    if (!node) return;
    node.scrollBy({ left: direction * Math.round(node.clientWidth * 0.8), behavior: "smooth" });
  }

  if (!row.items || row.items.length === 0) return null;

  return (
    <section className="row">
      <header className="row__head">
        <div>
          <h2>{row.title}</h2>
          {row.subtitle && <p className="row__subtitle">{row.subtitle}</p>}
        </div>
        <div className="row__arrows">
          <button type="button" aria-label="Scroll left" onClick={() => scroll(-1)}>
            ‹
          </button>
          <button type="button" aria-label="Scroll right" onClick={() => scroll(1)}>
            ›
          </button>
        </div>
      </header>

      <div className="row__track" ref={trackRef}>
        {row.items.map((item, index) => (
          <TitleCard
            key={item.id}
            item={item}
            variant={row.kind}
            rank={index + 1}
            onToggleWatchlist={onToggleWatchlist}
            signedIn={signedIn}
          />
        ))}
      </div>
    </section>
  );
}
