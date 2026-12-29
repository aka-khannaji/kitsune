// src/pages/HistoryPage.jsx
//
// Watch history: everything opened on Kitsune, newest first, grouped by day,
// with the rail it implies underneath ("Because you watched X").
//
// The entries come from the same table the home page's Continue watching rail
// reads, so the two can never disagree about what was watched. A history row is
// also the "forget this" control - removing it removes the resume point with it,
// which is what someone means when they remove a row from their history.
//
// React concepts:
//   useEffect  -> load the list when the page opens, cancel on the way out
//   useState   -> the payload, plus the id of a row being removed
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LoadingBar } from "../components/LoadingBar";
import { TitleRow } from "../components/TitleRow";
import { fetchHistory, forgetHistory } from "../api/history";
import { useAuth } from "../hooks/useAuth";
import { relativeTime } from "../utils/format";

// Day buckets, in the reader's own timezone. "Today" and "Yesterday" are worth
// naming; anything older gets its date.
function dayLabel(iso) {
  const then = new Date(iso);
  const today = new Date();
  const startOf = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const days = Math.round((startOf(today) - startOf(then)) / 86400000);
  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return then.toLocaleDateString("en-IN", { weekday: "long" });
  return then.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

function groupByDay(items) {
  const groups = [];
  for (const item of items) {
    const label = dayLabel(item.last_opened);
    const last = groups[groups.length - 1];
    if (last && last.label === label) last.items.push(item);
    else groups.push({ label, items: [item] });
  }
  return groups;
}

export function HistoryPage({ onNeedAuth }) {
  const { user, ready } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [removing, setRemoving] = useState(null);

  useEffect(() => {
    if (!user) {
      setData(null);
      return undefined;
    }
    let cancelled = false;
    setError(null);
    fetchHistory()
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [user]);

  async function remove(item) {
    setRemoving(item.id);
    try {
      await forgetHistory(item.id);
      setData((current) => {
        if (!current) return current;
        const items = current.items.filter((row) => row.id !== item.id);
        return { ...current, items, because: items.length ? current.because : null };
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setRemoving(null);
    }
  }

  if (!ready) return <div className="page-loading">Loading…</div>;

  if (!user) {
    return (
      <main className="history-page">
        <header className="page-head">
          <h1>Watch history</h1>
        </header>
        <div className="empty">
          <p>Your history is what you opened on Kitsune, newest first, with what to watch next because of it.</p>
          <p className="muted">
            It is saved to your account rather than this browser, so it follows you to another device.
          </p>
          <div className="empty__actions">
            <button type="button" className="btn btn--primary" onClick={onNeedAuth}>
              Sign in
            </button>
            <Link to="/anime" className="btn btn--glass">
              Browse without signing in
            </Link>
          </div>
        </div>
      </main>
    );
  }

  const items = data?.items || [];
  const groups = groupByDay(items);

  return (
    <main className="history-page">
      <LoadingBar active={!data && !error} />

      <header className="page-head">
        <h1>Watch history</h1>
        <p className="muted">
          {data ? `${items.length} ${items.length === 1 ? "title" : "titles"}` : "Loading…"}
        </p>
      </header>

      {error && (
        <div className="empty">
          <p>Could not load your history: {error}</p>
        </div>
      )}

      {data && items.length === 0 && (
        <div className="empty">
          <p>Nothing here yet.</p>
          <p className="muted">
            Open a title and it lands here. Continue watching on the home page is built from the same list.
          </p>
          <Link to="/anime" className="btn btn--primary">
            Find something to watch
          </Link>
        </div>
      )}

      {groups.map((group) => (
        <section className="history-day" key={group.label}>
          <h2 className="history-day__label">{group.label}</h2>
          <ul className="history-list">
            {group.items.map((item) => (
              <li className="history-row" key={item.id}>
                <Link to={`/title/${item.slug}`} className="history-row__art">
                  {item.banner || item.poster ? (
                    <img src={item.banner || item.poster} alt="" loading="lazy" />
                  ) : (
                    <span className="history-row__blank">{item.title}</span>
                  )}
                  {typeof item.progress_percent === "number" && (
                    <span className="history-row__bar">
                      <span style={{ width: `${item.progress_percent}%` }} />
                    </span>
                  )}
                </Link>
                <div className="history-row__body">
                  <Link to={`/title/${item.slug}`} className="history-row__title">
                    {item.title}
                  </Link>
                  <p className="history-row__meta">
                    {[
                      item.format === "MOVIE" ? "Film" : item.episodes ? `${item.episodes} ep` : item.format,
                      item.year,
                      item.score ? `${item.score.toFixed(1)}★` : null,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
                <div className="history-row__side">
                  <span className="history-row__when">{relativeTime(item.last_opened)}</span>
                  <button
                    type="button"
                    className="link-btn"
                    disabled={removing === item.id}
                    onClick={() => remove(item)}
                    aria-label={`Remove ${item.title} from history`}
                  >
                    {removing === item.id ? "Removing…" : "Remove"}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}

      {data?.because && (
        <div className="rows rows--tight">
          <TitleRow row={data.because} signedIn={Boolean(user)} />
        </div>
      )}
    </main>
  );
}
