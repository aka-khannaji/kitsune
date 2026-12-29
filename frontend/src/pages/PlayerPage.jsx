// src/pages/PlayerPage.jsx
//
// The player page: full-bleed, and honest about what it plays.
//
// Kitsune hosts no video. What a title page has is an official trailer, so this
// page plays that trailer and says "Trailer" in the chrome, in the action that
// starts it and in the line under it. Nobody should press play expecting the
// episode and get a trailer instead, so the page never pretends to be one:
// there is no episode picker, no server strip, and the way to the actual show
// is a link to the official streaming service.
//
// Nothing autoplays on load. The poster comes first and the trailer starts on a
// tap, because a page that starts making noise on arrival is not a player
// someone chose.
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useParams } from "react-router-dom";
import { useTitle } from "../hooks/useTitle";
import { useAuth } from "../hooks/useAuth";
import { LoadingBar } from "../components/LoadingBar";
import { recordHistory } from "../api/history";
import { readPrefs } from "../settings/prefs";

function playable(trailer) {
  return Boolean(trailer && trailer.site === "youtube" && String(trailer.id || "").trim());
}

export function PlayerPage() {
  const { slug } = useParams();
  const { title, loading, error } = useTitle(slug);
  const { user } = useAuth();
  // Off by default: the poster comes first unless the person asked for autoplay
  // in settings.
  const [started, setStarted] = useState(() => Boolean(readPrefs().autoplayTrailer));

  // A trailer start is a play, so it moves the title to the top of the history.
  useEffect(() => {
    if (title && user && started) recordHistory(title.id).catch(() => {});
  }, [title, user, started]);

  useEffect(() => {
    if (title) document.title = `Trailer: ${title.title} - Kitsune`;
  }, [title]);

  if (loading && !title) {
    return (
      <main className="player-page">
        <LoadingBar active />
        <div className="player-page__empty">
          <p className="muted">Loading the trailer…</p>
        </div>
      </main>
    );
  }

  if (error || !title) {
    return (
      <main className="player-page">
        <div className="player-page__empty">
          <h1>That title is not here</h1>
          <p className="muted">{error || "The catalogue has no title at that address."}</p>
          <Link to="/anime" className="btn btn--primary">
            Browse the catalogue
          </Link>
        </div>
      </main>
    );
  }

  const hasTrailer = playable(title.trailer);
  const art = title.banner || title.poster;

  // The page container animates a transform on every route change, and a
  // transformed ancestor becomes the containing block for `position: fixed` -
  // which would pin the player to a zero-height box instead of the viewport.
  // Rendering into the body keeps the player a real full-screen surface.
  const page = (
    <main className={`player-page${started ? " player-page--playing" : ""}`}>
      <div className="player-page__stage">
        {hasTrailer && started ? (
          // The frame is given its real 16:9 size as attributes and then fitted
          // by CSS. Without the attributes the embed can lay itself out at its
          // own default size in the corner of the box.
          <div className="player-page__video">
            <iframe
              className="player-page__frame"
              width="1280"
              height="720"
              src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(
                String(title.trailer.id).trim(),
              )}?autoplay=1&rel=0&modestbranding=1&playsinline=1`}
              title={`${title.title} trailer`}
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
              allowFullScreen
            />
          </div>
        ) : (
          <div className="player-page__poster" style={{ "--accent": title.accent || "#ff3d5a" }}>
            {art && <img src={art} alt="" />}
            <div className="player-page__scrim" />
            {hasTrailer ? (
              <button
                type="button"
                className="player-page__play"
                onClick={() => setStarted(true)}
                aria-label={`Play the ${title.title} trailer`}
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M8 5l12 7-12 7z" fill="currentColor" />
                </svg>
                <span>Play trailer</span>
              </button>
            ) : (
              <p className="player-page__noplay">No trailer for this title yet</p>
            )}
          </div>
        )}
      </div>

      <header className="player-page__chrome">
        <Link to={`/title/${title.slug}`} className="player-page__back">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
          Back
        </Link>
        <div className="player-page__meta">
          {/* The chrome names what is playing and what it is: a trailer. */}
          <p className="player-page__kicker">Trailer</p>
          <p className="player-page__title">{title.title}</p>
          <p className="player-page__facts">
            {[title.year, title.format === "MOVIE" ? "Film" : title.episodes ? `${title.episodes} ep` : title.format,
              title.score ? `${title.score.toFixed(1)} score` : null]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <Link to={`/title/${title.slug}#watch`} className="btn btn--glass player-page__watch">
          Where to watch
        </Link>
      </header>

      <p className="player-page__note">
        This is the trailer, not the episode. Kitsune hosts no video: the official streaming
        services on the title page are where the full show lives.
      </p>
    </main>
  );

  return typeof document === "undefined" ? page : createPortal(page, document.body);
}
