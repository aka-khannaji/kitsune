// src/pages/TitlePage.jsx
//
// The busiest component in the app, and the one that shows the real-time work.
//
// React concepts:
//   useParams            -> the :slug from the URL
//   useState             -> comments, live stats, and whether the trailer is open
//   useEffect            -> copy the fetched title into local state once it arrives
//   useLiveRoom          -> one socket for this title; incoming events update state
//   useCallback          -> keep the event handler stable between renders
//   useSelector          -> my rating and "in my list" come from the Redux store
//   useDispatch          -> rating and watchlist writes go through the store too
import { useCallback, useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { useParams } from "react-router-dom";
import { useTitle } from "../hooks/useTitle";
import { LoadingBar } from "../components/LoadingBar";
import { useAuth } from "../hooks/useAuth";
import { useLiveRoom } from "../hooks/useLiveRoom";
import { postComment } from "../api/community";
import { recordHistory } from "../api/history";
import {
  hydrateFromTitle,
  saveRating,
  selectIsInWatchlist,
  selectMyRating,
  toggleWatchlistItem,
} from "../store/librarySlice";
import { WatchProviders } from "../components/WatchProviders";
import { RatingStars } from "../components/RatingStars";
import { CommentThread } from "../components/CommentThread";
import { CastRow } from "../components/CastRow";
import { TitleRow } from "../components/TitleRow";
import { TrailerModal } from "../components/TrailerModal";

export function TitlePage({ onNeedAuth }) {
  const { slug } = useParams();
  const { title, loading, error } = useTitle(slug);
  const { user } = useAuth();
  const dispatch = useDispatch();

  const [comments, setComments] = useState([]);
  const [stats, setStats] = useState({ rating_avg: 0, rating_count: 0, watchers: 0 });
  // A second piece of local state: is the trailer overlay open?
  const [trailerOpen, setTrailerOpen] = useState(false);
  // Only a trailer we can actually play earns the button; anything else says so.
  const hasTrailer = Boolean(
    title && title.trailer && title.trailer.site === "youtube" && String(title.trailer.id || "").trim(),
  );

  // My rating and the "in my list" flag live in the Redux store, the same values
  // the cards on other pages read. titleId is null until the fetch lands.
  const titleId = title ? title.id : null;
  const myRating = useSelector(selectMyRating(titleId));
  const inWatchlist = useSelector(selectIsInWatchlist(titleId));

  // When the API response lands, seed the local state from it. This effect runs
  // again whenever a different title loads (slug change -> new `title` object).
  useEffect(() => {
    if (!title) return;
    setComments(title.comments.map((comment) => ({ ...comment, fresh: false })));
    setStats({ rating_avg: title.rating_avg, rating_count: title.rating_count, watchers: 0 });
    // This response already carries my rating and whether the title is in my
    // list, so the store takes those two from here instead of asking again.
    dispatch(hydrateFromTitle(title));
  }, [title, dispatch]);

  // Opening a title is a history entry. It is a best-effort write: a failure
  // here must never put an error over a page someone is reading, so the
  // rejection is swallowed and the rail simply misses one visit.
  useEffect(() => {
    if (!title || !user) return;
    recordHistory(title.id).catch(() => {});
  }, [title?.id, user]);

  // The tab title follows the title being looked at. The server writes the same
  // thing into the HTML for crawlers; see backend/app/meta.py.
  useEffect(() => {
    if (title) document.title = `${title.title}${title.year ? ` (${title.year})` : ""} - Kitsune`;
  }, [title]);

  // One handler for every socket event on this title's room.
  const handleEvent = useCallback((event) => {
    if (event.type === "comment.created") {
      setComments((current) => {
        if (current.some((item) => item.id === event.comment.id)) return current; // our own echo
        return [{ ...event.comment, fresh: true }, ...current];
      });
    }
    if (event.type === "rating.updated") {
      setStats((current) => ({
        ...current,
        rating_avg: event.rating_avg,
        rating_count: event.rating_count,
      }));
    }
    if (event.type === "presence") {
      setStats((current) => ({ ...current, watchers: event.watchers }));
    }
  }, []);

  const connected = useLiveRoom(title ? [`title:${title.id}`] : [], handleEvent);

  async function handleRate(score) {
    if (!user) {
      onNeedAuth();
      return;
    }
    // .unwrap() gives the thunk's payload back as a normal promise: it throws on
    // failure and returns the data on success, so the average can be refreshed.
    const result = await dispatch(saveRating({ titleId: title.id, score })).unwrap();
    setStats({ rating_avg: result.average, rating_count: result.count, watchers: stats.watchers });
  }

  async function handlePost(body) {
    const created = await postComment(title.id, body);
    setComments((current) =>
      current.some((item) => item.id === created.id) ? current : [{ ...created, fresh: true }, ...current]
    );
  }

  function toggleWatchlist() {
    if (!user) {
      onNeedAuth();
      return;
    }
    dispatch(toggleWatchlistItem({ titleId: title.id, inList: inWatchlist, item: title }));
  }

  // The "More like this" row had an empty handler before; it uses the same
  // dispatch as every other card now.
  function toggleSimilar(item, inList) {
    if (!user) {
      onNeedAuth();
      return;
    }
    dispatch(toggleWatchlistItem({ titleId: item.id, inList, item }));
  }

  // A skeleton, not a blank page and not the previous title: clicking a card in
  // "More like this" used to leave the old page on screen until the new one
  // arrived, which read as a dead click.
  if (loading && !title) {
    return (
      <>
        <LoadingBar active />
        <main className="title-page title-skeleton" aria-busy="true">
          <div className="title-skeleton__banner" />
          <div className="title-skeleton__body">
            <div className="title-skeleton__poster" />
            <div className="title-skeleton__lines">
              <div className="sk-line sk-line--title" />
              <div className="sk-line sk-line--meta" />
              <div className="sk-line sk-line--text" />
              <div className="sk-line sk-line--text" />
              <div className="sk-line sk-line--short" />
            </div>
          </div>
        </main>
      </>
    );
  }
  if (error) return <div className="page-loading">Could not load this title: {error}</div>;
  if (!title) return null;

  return (
    <main className="title-page">
      <div
        className="title-hero"
        style={{
          backgroundImage: title.banner ? `url(${title.banner})` : title.poster ? `url(${title.poster})` : undefined,
          "--accent": title.accent || "#ff3d5a",
        }}
      >
        <div className="title-hero__scrim" />
        <div className="title-hero__inner">
          {title.poster && <img className="title-hero__poster" src={title.poster} alt={`${title.title} poster`} />}
          <div className="title-hero__text">
            <p className="hero__eyebrow">
              {title.format || "Series"} · {title.status || ""} · {title.studios[0] || ""}
            </p>
            <h1>{title.title}</h1>
            {title.title_romaji && title.title_romaji !== title.title && (
              <p className="title-hero__alt">{title.title_romaji}</p>
            )}
            <p className="hero__meta">
              <span className="score-chip">{title.score ? title.score.toFixed(1) : "NR"}</span>
              <span>{title.year || "—"}</span>
              <span>{title.episodes ? `${title.episodes} episodes` : "Episodes TBA"}</span>
              <span>{title.duration ? `${title.duration} min` : ""}</span>
            </p>
            <div className="title-hero__genres">
              {title.genres.map((genre) => (
                <span key={genre} className="chip chip--static">
                  {genre}
                </span>
              ))}
            </div>
            <div className="hero__actions">
              {hasTrailer ? (
                <button
                  type="button"
                  className="btn btn--primary"
                  onClick={() => {
                    setTrailerOpen(true);
                    // A play moves the title back to the top of the history.
                    if (user && title) recordHistory(title.id).catch(() => {});
                  }}
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M8 5l12 7-12 7z" fill="currentColor" />
                  </svg>
                  Watch trailer
                </button>
              ) : (
                <span className="btn btn--glass btn--off" aria-disabled="true">
                  No trailer yet
                </span>
              )}
              <button
                type="button"
                className={inWatchlist ? "btn btn--glass btn--on" : "btn btn--glass"}
                onClick={toggleWatchlist}
              >
                {inWatchlist ? "✓ In my list" : "+ My list"}
              </button>
              <a className={title.trailer ? "btn btn--glass" : "btn btn--primary"} href="#watch">
                Where to watch
              </a>
            </div>
          </div>
        </div>
      </div>

      <div className="title-body">
        <div className="title-main">
          <p className="synopsis">{title.synopsis}</p>

          <CastRow characters={title.characters} />

          <CommentThread
            comments={comments}
            watchers={stats.watchers}
            connected={connected}
            onPost={handlePost}
            signedIn={Boolean(user)}
            onNeedAuth={onNeedAuth}
          />
        </div>

        <aside className="title-side">
          <section className="panel">
            <h2>Member rating</h2>
            <RatingStars
              average={stats.rating_avg}
              count={stats.rating_count}
              myRating={myRating}
              onRate={handleRate}
              signedIn={Boolean(user)}
            />
            <p className="muted panel__note">
              One rating per member, saved to your account. Change it any time.
            </p>
          </section>

          <div id="watch">
            <WatchProviders watch={title.watch} />
          </div>
        </aside>
      </div>

      {trailerOpen && (
        <TrailerModal
          trailer={title.trailer}
          title={title.title}
          year={title.year}
          poster={title.banner || title.poster}
          onClose={() => setTrailerOpen(false)}
        />
      )}

      {title.similar.length > 0 && (
        <div className="rows rows--tight">
          <TitleRow
            row={{ key: "similar", title: "More like this", kind: "poster", items: title.similar }}
            signedIn={Boolean(user)}
            onToggleWatchlist={toggleSimilar}
          />
        </div>
      )}
    </main>
  );
}
