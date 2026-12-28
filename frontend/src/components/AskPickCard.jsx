// src/components/AskPickCard.jsx
//
// React concept: a "presentational" component. It receives one pick and one
// reason from the API and renders them. No state, no fetching.
import { Link } from "react-router-dom";

// Picks can come from our own catalogue (a path like /title/one-piece) or from
// the live AniList search (a full https URL). One helper picks the right element.
function isExternal(url) {
  return typeof url === "string" && url.startsWith("http");
}

export function AskPickCard({ pick, index = 0 }) {
  const href = pick.url || `/title/${pick.slug}`;
  const TitleTag = isExternal(href) ? "a" : Link;
  const linkProps = isExternal(href)
    ? { href, target: "_blank", rel: "noopener noreferrer" }
    : { to: href };

  return (
    <article
      className="ask-pick"
      style={{
        "--accent": pick.score >= 8 ? "#3ddc97" : "#ff8a3d",
        // 20 ms apart, capped, so a simultaneous arrival looks tidy without
        // ever holding the cards back. Reduced motion turns this off in CSS.
        "--enter-delay": `${Math.min(index * 20, 120)}ms`,
      }}
    >
      <TitleTag {...linkProps} className="ask-pick__poster">
        {pick.poster ? (
          <img src={pick.poster} alt="" width="220" height="310" loading="lazy" decoding="async" />
        ) : (
          <span className="ask-pick__fallback">{pick.title}</span>
        )}
      </TitleTag>

      <div className="ask-pick__body">
        <h3 className="ask-pick__title">
          <TitleTag {...linkProps}>{pick.title}</TitleTag>
        </h3>
        <p className="ask-pick__meta">
          {pick.year || "—"} · {pick.episodes ? `${pick.episodes} ep` : pick.format || "Series"}
          {pick.score ? ` · ${pick.score.toFixed(1)} ★` : ""}
          {pick.free ? " · Free to watch" : ""}
          {isExternal(href) ? <span className="ask-pick__offsite">on AniList</span> : null}
        </p>
        {pick.why ? <p className="ask-pick__why">{pick.why}</p> : null}
        {pick.reason ? <p className="ask-pick__reason">{pick.reason}</p> : null}
        {pick.official && pick.official.length > 0 && (
          <p className="ask-pick__official">
            Official: {pick.official.slice(0, 3).map((link) => link.site).join(" · ")}
          </p>
        )}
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
