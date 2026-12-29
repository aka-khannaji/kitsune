// src/components/TitleCard.jsx
//
// React concepts:
//   props        -> one `item` object from the API, plus a variant flag
//   useState     -> hover state, used to show the quick actions overlay
//   event handlers -> onClick handlers that call props callbacks
//
// The card itself does not fetch anything: it renders what the row gave it.
//
// Two things are deliberate:
//   * the title is always visible under the poster. It used to live only in a
//     hover overlay, which on a phone meant artwork and a score with no name.
//   * the overlay is hidden with visibility, not just opacity, so its buttons
//     leave the tab order while they are invisible. Focusing the card (its
//     poster link or its title link) brings the overlay back, so a keyboard
//     user can still reach the actions.
//
// One value does not come from props: the "in my list" flag is read from the
// Redux store, so a click on one card updates every card of that title.
import { useRef, useState } from "react";
import { useSelector } from "react-redux";
import { Link } from "react-router-dom";
import { selectIsInWatchlist } from "../store/librarySlice";

export function TitleCard({ item, variant = "poster", rank, onToggleWatchlist, signedIn }) {
  const [hovered, setHovered] = useState(false);
  const cardRef = useRef(null);

  // Card tilt: the poster leans a few degrees toward the pointer and a soft
  // highlight follows it. Mouse only (a touch has no hover to tilt against),
  // off entirely under prefers-reduced-motion, and written straight to the
  // element's CSS variables so a pointer move never re-renders React.
  const onPointerMove = (event) => {
    const el = cardRef.current;
    if (!el || event.pointerType !== "mouse") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const rect = el.getBoundingClientRect();
    const px = (event.clientX - rect.left) / rect.width;
    const py = (event.clientY - rect.top) / rect.height;
    el.style.setProperty("--tilt-y", `${((px - 0.5) * 7).toFixed(2)}deg`);
    el.style.setProperty("--tilt-x", `${((0.5 - py) * 7).toFixed(2)}deg`);
    el.style.setProperty("--sweep-x", `${(px * 100).toFixed(1)}%`);
    el.style.setProperty("--sweep-y", `${(py * 100).toFixed(1)}%`);
  };

  const onPointerLeave = () => {
    const el = cardRef.current;
    setHovered(false);
    if (!el) return;
    el.style.setProperty("--tilt-y", "0deg");
    el.style.setProperty("--tilt-x", "0deg");
  };

  const onPointerEnter = (event) => {
    setHovered(true);
    onPointerMove(event);
  };
  // useSelector runs this small selector against the store on every render.
  const inList = useSelector(selectIsInWatchlist(item.id));
  const meta = [item.year || null, item.episodes ? `${item.episodes} ep` : item.format || null]
    .filter(Boolean)
    .join(" · ");

  return (
    <article
      className={`card card--${variant}`}
      ref={cardRef}
      onPointerEnter={onPointerEnter}
      onPointerMove={onPointerMove}
      onPointerLeave={onPointerLeave}
      style={{ "--accent": item.accent || "#ff3d5a" }}
    >
      {variant === "ranked" && <span className="card__rank">{rank}</span>}

      <div className="card__stack">
        <span className="card__sweep" aria-hidden="true" />
        <div className="card__media">
          <Link to={`/title/${item.slug}`} className="card__link" aria-label={item.title}>
            <div className="card__poster">
              {item.banner || item.poster ? (
                <img
                  src={item.banner || item.poster}
                  alt=""
                  width="320"
                  height="180"
                  loading="lazy"
                  decoding="async"
                />
              ) : (
                <div className="card__poster-fallback">{item.title}</div>
              )}
              <span className={`card__score card__score--${item.score >= 8 ? "great" : "ok"}`}>
                {item.score ? item.score.toFixed(1) : "NR"}
              </span>
              {item.free && <span className="card__free">Free</span>}
              {item.progress_percent !== undefined && item.progress_percent !== null && (
                <div className="card__progress">
                  <span style={{ width: `${item.progress_percent}%` }} />
                </div>
              )}
            </div>
          </Link>

          <div className={hovered ? "card__info card__info--shown" : "card__info"}>
            <div className="card__info-actions">
              <Link to={`/title/${item.slug}`} className="icon-btn icon-btn--play" aria-label="Open">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M8 5l12 7-12 7z" fill="currentColor" />
                </svg>
              </Link>
              <button
                type="button"
                className={inList ? "icon-btn icon-btn--on" : "icon-btn"}
                aria-label={inList ? "Remove from my list" : "Add to my list"}
                onClick={(event) => {
                  event.preventDefault();
                  // The parent page owns the sign-in check and the dispatch;
                  // it gets the current state too, so it never has to guess.
                  onToggleWatchlist && onToggleWatchlist(item, inList);
                }}
              >
                {inList ? "✓" : "+"}
              </button>
            </div>
            <p className="card__info-rating">
              {item.rating_count > 0
                ? `${item.rating_avg.toFixed(1)} ★ · ${item.rating_count} ratings`
                : signedIn
                ? "No member ratings yet"
                : "Sign in to rate"}
            </p>
          </div>
        </div>

        {/* Always on screen, on every device: the name of the thing. */}
        <div className="card__caption">
          <Link to={`/title/${item.slug}`} className="card__caption-title">
            {item.title}
          </Link>
          {meta && <span className="card__caption-meta">{meta}</span>}
        </div>
      </div>
    </article>
  );
}
