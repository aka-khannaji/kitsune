// src/pages/BrowsePage.jsx
//
// Category browsing, built as four separate facets rather than one merged
// dropdown. Format (series, movies, OVA, ONA...) and audience (shounen,
// seinen...) are different things from genre, and AniList models them that
// way: format and genres are Media fields, the audience labels are tags, and
// "demographic" is not a field at all. See backend/app/taxonomy.py.
//
// React concepts:
//   useSearchParams -> the whole filter state lives in the URL, so a browse
//                      view is shareable and the back button works
//   useEffect       -> refetch when any facet changes
//   useState        -> the payload (items + facet counts) and loading
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { browseTitles } from "../api/catalog";
import { TitleCard } from "../components/TitleCard";
import { useAuth } from "../hooks/useAuth";
import { setWatchlist } from "../api/community";

const FACETS = ["format", "demographic", "genre", "story"];
const SORTS = [
  ["popularity", "Most popular"],
  ["score", "Highest rated"],
  ["newest", "Newest"],
];

export function BrowsePage({ onNeedAuth }) {
  const [params, setParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const { user } = useAuth();

  const active = Object.fromEntries(FACETS.map((key) => [key, params.get(key) || ""]));
  const sort = params.get("sort") || "popularity";
  const activeCount = FACETS.filter((key) => active[key]).length;

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    browseTitles({ ...active, sort })
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch(() => {
        if (!cancelled) setData(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // One dependency per facet: the object above is rebuilt every render.
  }, [active.format, active.demographic, active.genre, active.story, sort]);

  function setFacet(key, value) {
    const next = { ...active, [key]: active[key] === value ? "" : value };
    if (sort !== "popularity") next.sort = sort;
    setParams(Object.fromEntries(Object.entries(next).filter(([, entry]) => entry)));
  }

  function clearAll() {
    setParams(sort === "popularity" ? {} : { sort });
  }

  async function toggleWatchlist(item) {
    if (!user) {
      onNeedAuth();
      return;
    }
    const result = await setWatchlist(item.id, item.in_watchlist ? "remove" : "add");
    setData((current) =>
      current
        ? {
            ...current,
            items: current.items.map((entry) =>
              entry.id === item.id ? { ...entry, in_watchlist: result.in_watchlist } : entry
            ),
          }
        : current
    );
  }

  const groups = data?.groups || [];

  return (
    <main className="browse-page">
      <header className="browse-head">
        <p className="ask-page__eyebrow">Browse</p>
        <h1>Find something by category</h1>
        <p>
          Four separate axes, because they are different things: a shounen OVA is a format and an
          audience, not a genre. Pick one or combine them.
        </p>
      </header>

      <section className="browse-facets" aria-label="Filters">
        {groups.map((group) => (
          <div key={group.key} className="browse-group">
            <div className="browse-group__head">
              <span className="browse-group__label">{group.label}</span>
              {group.key === "demographic" && group.untagged > 0 && (
                <span className="browse-group__note">
                  {group.untagged} {group.untagged === 1 ? "title carries" : "titles carry"} no audience
                  tag in AniList, so they sit outside every audience
                </span>
              )}
            </div>
            <div className="browse-chips">
              {group.values.map((value) => {
                const isActive = active[group.key] === value.value;
                const entry = group.key === "format" ? " browse-chip--entry" : "";
                return (
                  <button
                    key={value.value}
                    type="button"
                    aria-pressed={isActive}
                    className={`chip browse-chip${entry}${isActive ? " chip--active" : ""}`}
                    onClick={() => setFacet(group.key, value.value)}
                  >
                    {value.label}
                    <span className="browse-chip__count">{value.count}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
        {loading && !data && <p className="browse-count">Loading categories…</p>}
      </section>

      <div className="browse-bar">
        <p className="browse-count" aria-live="polite">
          {loading ? "Filtering…" : `${data?.total ?? 0} ${data?.total === 1 ? "title" : "titles"}`}
          {activeCount > 0 && (
            <button type="button" className="chip chip--clear browse-clear" onClick={clearAll}>
              Clear {activeCount === 1 ? "filter" : `${activeCount} filters`}
            </button>
          )}
        </p>
        <label className="browse-sort">
          <span className="browse-sort__label">Sort</span>
          <select
            value={sort}
            onChange={(event) => {
              const next = { ...active };
              if (event.target.value !== "popularity") next.sort = event.target.value;
              setParams(Object.fromEntries(Object.entries(next).filter(([, entry]) => entry)));
            }}
          >
            {SORTS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="grid">
        {(data?.items || []).map((item) => (
          <TitleCard
            key={item.id}
            item={item}
            onToggleWatchlist={toggleWatchlist}
            signedIn={Boolean(user)}
          />
        ))}
      </div>

      {!loading && data && data.items.length === 0 && (
        <p className="browse-empty">
          Nothing matches that combination. Clear a filter, or{" "}
          <button type="button" className="link-inline" onClick={clearAll}>
            start again
          </button>
          .
        </p>
      )}
    </main>
  );
}
