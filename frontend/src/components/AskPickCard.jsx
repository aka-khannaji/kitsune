// src/components/AskPickCard.jsx
//
// React concept: a "presentational" component. It receives one pick and one
// reason from the API and renders them. No state, no fetching.
import { Link } from "react-router-dom";

export function AskPickCard({ pick }) {
  return (
    <article className="ask-pick" style={{ "--accent": pick.score >= 8 ? "#3ddc97" : "#ff8a3d" }}>
      <Link to={`/title/${pick.slug}`} className="ask-pick__poster">
        {pick.poster ? (
          <img src={pick.poster} alt="" width="220" height="310" loading="lazy" decoding="async" />
        ) : (
          <span className="ask-pick__fallback">{pick.title}</span>
        )}
      </Link>

      <div className="ask-pick__body">
        <h3 className="ask-pick__title">
          <Link to={`/title/${pick.slug}`}>{pick.title}</Link>
        </h3>
        <p className="ask-pick__meta">
          {pick.year || "—"} · {pick.episodes ? `${pick.episodes} ep` : pick.format || "Series"}
          {pick.score ? ` · ${pick.score.toFixed(1)} ★` : ""}
          {pick.free ? " · Free to watch" : ""}
        </p>
        {pick.reason ? <p className="ask-pick__reason">{pick.reason}</p> : null}
        <div className="ask-pick__genres">
          {(pick.genres || []).slice(0, 3).map((genre) => (
            <span key={genre} className="ask-pick__genre">
              {genre}
            </span>
          ))}
        </div>
      </div>
    </article>
  );
}
