// src/components/HeroBanner.jsx
//
// React concepts:
//   useState  -> which hero title is showing
//   useEffect -> a timer that advances it every 9 seconds; the returned function
//                clears the timer so it cannot keep running after unmount
//   props     -> `items` comes from HomePage, this component never fetches
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

export function HeroBanner({ items }) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (!items || items.length < 2) return undefined;
    const timer = setInterval(() => {
      setIndex((current) => (current + 1) % items.length);
    }, 9000);
    return () => clearInterval(timer);
  }, [items]);

  if (!items || items.length === 0) return null;
  const active = items[index] || items[0];

  return (
    <section className="hero">
      {/* An <img> rather than a CSS background: the browser can discover it
          early, give it fetchpriority="high", and it becomes the Largest
          Contentful Paint without waiting for layout. */}
      <div className="hero__art" style={{ "--accent": active.accent || "#ff3d5a" }}>
        {(active.banner || active.poster) && (
          <img
            key={active.banner || active.poster}
            src={active.banner || active.poster}
            alt=""
            width="900"
            height="506"
            fetchPriority="high"
            decoding="async"
          />
        )}
      </div>
      <div className="hero__scrim" />
      <div className="hero__content">
        <p className="hero__eyebrow">
          <span className="pill pill--live">Trending</span>
          {active.genres.slice(0, 3).join(" · ")}
        </p>
        <h1 className="hero__title">{active.title}</h1>
        <p className="hero__meta">
          <span className="score-chip">{active.score ? active.score.toFixed(1) : "NR"}</span>
          <span>{active.year || "—"}</span>
          <span>{active.episodes ? `${active.episodes} episodes` : active.format || "Series"}</span>
          <span className="hero__community">
            {active.rating_count > 0
              ? `${active.rating_avg.toFixed(1)} from ${active.rating_count} member ratings`
              : "Be the first to rate it"}
          </span>
        </p>
        <p className="hero__synopsis">{active.synopsis}</p>
        <div className="hero__actions">
          <Link to={`/title/${active.slug}`} className="btn btn--primary">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M8 5l12 7-12 7z" fill="currentColor" />
            </svg>
            Watch options
          </Link>
          <Link to={`/title/${active.slug}`} className="btn btn--glass">
            More info
          </Link>
        </div>
      </div>
      <div className="hero__dots">
        {items.map((item, dotIndex) => (
          <button
            key={item.id}
            type="button"
            aria-label={`Show ${item.title}`}
            className={dotIndex === index ? "dot dot--active" : "dot"}
            onClick={() => setIndex(dotIndex)}
          >
            <span className="dot__mark" />
          </button>
        ))}
      </div>
    </section>
  );
}
