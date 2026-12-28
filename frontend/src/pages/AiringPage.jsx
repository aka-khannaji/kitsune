// src/pages/AiringPage.jsx
//
// The airing calendar: what the catalogue has scheduled, in IST, with a
// countdown that ticks without refetching.
//
// The catalogue is mostly finished shows, so this page is built to be useful
// when the week is empty too: it says so, then shows the next episode that is
// actually coming, then the titles that are still running, then the ones with
// no date, then the finished ones behind a control. Nothing is hidden and
// nothing is guessed at.
//
// React concepts:
//   useState + useEffect -> the payload, loaded once
//   useNow()             -> one clock for every countdown on the page
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchAiring } from "../api/catalog";
import { useNow } from "../hooks/useNow";
import { countdown } from "../utils/format";

function Poster({ episode }) {
  return (
    <Link to={`/title/${episode.slug}`} className="airing-row__poster" aria-hidden="true" tabIndex={-1}>
      {episode.poster ? <img src={episode.poster} alt="" loading="lazy" /> : <span className="airing-row__blank" />}
    </Link>
  );
}

function EpisodeRow({ episode, now }) {
  const seconds = episode.airing_at - Math.floor(now / 1000);
  return (
    <li className="airing-row">
      <Poster episode={episode} />
      <div className="airing-row__body">
        <Link to={`/title/${episode.slug}`} className="airing-row__title">
          {episode.title}
        </Link>
        <p className="airing-row__meta">
          Episode {episode.episode} · {episode.airing_ist}
        </p>
      </div>
      <span className={`airing-chip${seconds <= 0 ? " airing-chip--now" : ""}`}>{countdown(seconds)}</span>
    </li>
  );
}

function TitleLine({ item }) {
  return (
    <li>
      <Link to={`/title/${item.slug}`}>{item.title}</Link>
      <span className="airing-plain__note">{item.note}</span>
    </li>
  );
}

export function AiringPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const now = useNow();

  useEffect(() => {
    let cancelled = false;
    fetchAiring(7)
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch(() => {
        if (!cancelled) setError("The schedule could not be loaded just now.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return (
      <main className="airing-page">
        <p className="error">{error}</p>
        <p className="muted">Try again in a minute, or browse the catalogue in the meantime.</p>
        <Link to="/browse" className="btn btn--primary">
          Browse the catalogue
        </Link>
      </main>
    );
  }

  if (!data) {
    return (
      <main className="airing-page">
        <p className="muted">Loading the schedule…</p>
      </main>
    );
  }

  const daysWithEpisodes = (data.days || []).filter((day) => day.episodes.length > 0);
  const listedSlugs = new Set((data.next_up || []).map((episode) => episode.slug));
  const airingElsewhere = (data.airing || []).filter((item) => !listedSlugs.has(item.slug));

  return (
    <main className="airing-page">
      <header className="airing-head">
        <p className="airing-eyebrow">Airing calendar</p>
        <h1>This week</h1>
        <p className="muted">
          {data.window_label} · times in IST
        </p>
      </header>

      {data.note && <p className="airing-note">{data.note}</p>}

      {daysWithEpisodes.length > 0 && (
        <section className="airing-section">
          {daysWithEpisodes.map((day) => (
            <div key={day.day} className="airing-day">
              <h2 className="airing-day__label">{day.label}</h2>
              <ul className="airing-list">
                {day.episodes.map((episode) => (
                  <EpisodeRow key={`${episode.slug}-${episode.episode}`} episode={episode} now={now} />
                ))}
              </ul>
            </div>
          ))}
        </section>
      )}

      {data.next_up.length > 0 && (
        <section className="airing-section">
          <h2 className="airing-section__title">Next up</h2>
          <ul className="airing-list">
            {data.next_up.map((episode) => (
              <EpisodeRow key={`next-${episode.slug}-${episode.episode}`} episode={episode} now={now} />
            ))}
          </ul>
        </section>
      )}

      {/* Only titles whose next episode is not already in "Next up": the same
          two shows used to appear in both lists, one directly under the other. */}
      {airingElsewhere.length > 0 && (
        <section className="airing-section">
          <h2 className="airing-section__title">Still airing</h2>
          <ul className="airing-plain">
            {airingElsewhere.map((item) => (
              <TitleLine key={item.slug} item={item} />
            ))}
          </ul>
        </section>
      )}

      {data.undated.length > 0 && (
        <section className="airing-section">
          <h2 className="airing-section__title">No date yet</h2>
          <ul className="airing-plain">
            {data.undated.map((item) => (
              <TitleLine key={item.slug} item={item} />
            ))}
          </ul>
        </section>
      )}

      {data.finished.length > 0 && (
        <details className="airing-finished">
          <summary>
            {data.finished.length} {data.finished.length === 1 ? "title has" : "titles have"} finished airing
          </summary>
          <ul className="airing-plain">
            {data.finished.map((item) => (
              <TitleLine key={item.slug} item={item} />
            ))}
          </ul>
        </details>
      )}

      <p className="airing-foot">
        Schedule from AniList, for the {data.totals.titles} titles in the catalogue. Times are India Standard Time.
      </p>
    </main>
  );
}
