// src/components/AiringBand.jsx
//
// The home page's way into the airing calendar, and the only one on a phone:
// the nav hides its links under 860px, so a page with no band here would be
// unreachable on the device the calendar is built for.
//
// It shows at most two episodes - the next ones - and a link to the full week.
// If the request fails or nothing is scheduled, it renders nothing at all: a
// home page should not carry an empty box.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchAiring } from "../api/catalog";
import { useNow } from "../hooks/useNow";
import { countdown } from "../utils/format";

// The server writes this week's schedule into the HTML alongside the home
// payload. On a phone this band is the biggest block on the page, so its
// heading is what the browser measures as the largest paint: reading it inline
// keeps that paint with the rest of the page instead of a round trip later.
function inlineAiring() {
  if (typeof document === "undefined") return null;
  const node = document.getElementById("kitsune-airing");
  if (!node) return null;
  try {
    return JSON.parse(node.textContent || "null");
  } catch {
    return null;
  }
}

const INLINE_AIRING = inlineAiring();

export function AiringBand() {
  const [data, setData] = useState(INLINE_AIRING);
  const now = useNow();

  useEffect(() => {
    if (INLINE_AIRING) return undefined;
    let cancelled = false;
    fetchAiring(7)
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch(() => {
        if (!cancelled) setData(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const next = (data?.next_up || []).slice(0, 2);
  if (next.length === 0) return null;

  const thisWeek = data.totals.episodes_this_week > 0;

  return (
    <section className="airing-band">
      <div className="airing-band__head">
        <p className="airing-eyebrow">Airing</p>
        <h2>{thisWeek ? "This week's episodes" : "Next episode"}</h2>
      </div>

      <ul className="airing-band__list">
        {next.map((episode) => {
          const seconds = episode.airing_at - Math.floor(now / 1000);
          return (
            <li key={`${episode.slug}-${episode.episode}`} className="airing-band__row">
              <Link to={`/title/${episode.slug}`} className="airing-band__title">
                {episode.title}
              </Link>
              <span className="airing-band__meta">
                Episode {episode.episode} · {episode.airing_ist}
              </span>
              <span className={`airing-chip${seconds <= 0 ? " airing-chip--now" : ""}`}>{countdown(seconds)}</span>
            </li>
          );
        })}
      </ul>

      <Link to="/airing" className="airing-band__link">
        See the full calendar
      </Link>
    </section>
  );
}
