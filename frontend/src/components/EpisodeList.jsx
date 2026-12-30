// src/components/EpisodeList.jsx
//
// The episode list on a title page. What the catalogue actually holds is an
// episode count per title - it has no per-episode titles or air dates for a
// finished series - so the rows are numbered and say "Episode N" and nothing
// more. Inventing names to make the list look fuller would be worse than a thin
// list, and it would be wrong the moment someone checked.
//
// A show with 500 episodes does not need 500 rows on first paint, so the list
// opens with the first 24 and the button shows the rest. The button is the only
// control here and it does exactly one thing.
import { useState } from "react";

const FIRST_PAGE = 24;

export function EpisodeList({ title }) {
  const [expanded, setExpanded] = useState(false);
  const total = title?.episodes || 0;

  // A film has no episodes, and a one-episode ONA is not a list.
  if (total < 2) return null;

  const shown = expanded ? total : Math.min(total, FIRST_PAGE);
  const numbers = Array.from({ length: shown }, (_, index) => index + 1);

  return (
    <section className="episode-list" aria-labelledby="episode-list-title">
      <div className="row__head">
        <h2 id="episode-list-title">Episodes</h2>
        <p className="muted episode-list__count">
          {total} {total === 1 ? "episode" : "episodes"}
        </p>
      </div>

      <ol className="episode-list__rows">
        {numbers.map((number) => (
          <li key={number} className="episode-row">
            <span className="episode-row__number">{number}</span>
            <span className="episode-row__title">Episode {number}</span>
          </li>
        ))}
      </ol>

      {total > FIRST_PAGE && (
        <button
          type="button"
          className="btn btn--glass episode-list__more"
          onClick={() => setExpanded((value) => !value)}
        >
          {expanded ? "Show fewer" : `Show all ${total} episodes`}
        </button>
      )}

      <p className="episode-list__note">
        Numbered from the catalogue's episode count. Per-episode titles and air dates are not in
        the catalogue yet, so the rows do not claim any.
      </p>
    </section>
  );
}
