// src/components/RatingStars.jsx
//
// React concepts:
//   useState  -> hover value, so the stars preview before you click
//   props     -> the average from the server, your own score, and an onRate
//                callback that the parent page uses to POST the rating
//
// The scale is 1-10 in the database but 5 stars on screen, so score = star * 2.
import { useState } from "react";

const STARS = [1, 2, 3, 4, 5];

export function RatingStars({ average, count, myRating, onRate, signedIn }) {
  const [hover, setHover] = useState(0);

  // Width of the filled overlay in percent, either from hover or the average.
  const shown = hover ? hover * 2 : myRating || average || 0;
  const filledPercent = Math.max(0, Math.min(100, (shown / 10) * 100));

  function handleClick(star) {
    if (!signedIn) return;
    onRate(star * 2);
  }

  return (
    <div className="rating">
      <div className="rating__stars" onMouseLeave={() => setHover(0)}>
        <div className="rating__bg" aria-hidden="true">
          {STARS.map((star) => (
            <span key={star}>★</span>
          ))}
        </div>
        <div className="rating__fill" style={{ width: `${filledPercent}%` }} aria-hidden="true">
          {STARS.map((star) => (
            <span key={star}>★</span>
          ))}
        </div>
        <div className="rating__hit">
          {STARS.map((star) => (
            <button
              key={star}
              type="button"
              aria-label={`Rate ${star * 2} out of 10`}
              onMouseEnter={() => setHover(star)}
              onClick={() => handleClick(star)}
              disabled={!signedIn}
            />
          ))}
        </div>
      </div>

      <div className="rating__meta">
        <strong>{(myRating || average || 0).toFixed(1)}</strong>
        <span className="muted">
          {myRating
            ? "your rating"
            : count > 0
            ? `average from ${count} member${count === 1 ? "" : "s"}`
            : signedIn
            ? "no ratings yet - be the first"
            : "sign in to rate"}
        </span>
      </div>
    </div>
  );
}
