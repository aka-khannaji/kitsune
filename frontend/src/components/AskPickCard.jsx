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

  const providers = (pick.official || []).map((link) => link.site).filter(Boolean);
  const firstProvider = providers[0] || null;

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
      <div className="ask-pick__top">
        <TitleTag {...linkProps} className="ask-pick__poster">
          {pick.poster ? (
            <img src={pick.poster} alt="" width="220" height="310" loading="lazy" decoding="async" />
          ) : (
            <span className="ask-pick__fallback">{pick.title}</span>
          )}
        </TitleTag>

        <div className="ask-pick__head">
          <h3 className="ask-pick__title">
            <TitleTag {...linkProps}>{pick.title}</TitleTag>
          </h3>
          <p className="ask-pick__meta">
            {pick.year || "—"} · {pick.episodes ? `${pick.episodes} ep` : pick.format || "Series"}
            {pick.score ? ` · ${pick.score.toFixed(1)} ★` : ""}
            {pick.free ? " · Free to watch" : ""}
            {/* Citation: the facts on this line come from AniList. Separated by
                a middot so it reads as a source, not as part of the sentence. */}
            <span className="ask-cite ask-cite--facts" title="Year, episode count and score from our catalogue">
              <span className="ask-cite__sep" aria-hidden="true">·</span> Catalogue
            </span>
            {isExternal(href) ? <span className="ask-pick__offsite">opens on AniList</span> : null}
          </p>
          {providers.length > 0 && (
            <p className="ask-pick__stream">
              {/* One source chip, not a list plus a chip that repeats its first
                  item: the chip names the service and counts the rest. */}
              <span className="ask-cite" title="Streaming availability from JustWatch">
                {firstProvider}
                {providers.length > 1 ? ` +${providers.length - 1}` : ""}
              </span>
            </p>
          )}
        </div>
      </div>

      {/* The reason gets the full row: it is the part a reader actually reads,
          and there is no document behind it, so it carries no citation chip. */}
      {pick.reason ? <p className="ask-pick__reason">{pick.reason}</p> : null}

      <div className="ask-pick__genres">
        {(pick.genres || []).slice(0, 3).map((genre) => (
          <span key={genre} className="ask-pick__genre">
            {genre}
          </span>
        ))}
      </div>
    </article>
  );
}
