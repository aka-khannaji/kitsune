// src/pages/BrowsePage.jsx
//
// Category browsing that still looks like the site: the home page's hero, then
// rows of categories. The filters are not a wall of chips at the top - they
// live behind one "Filters" control, closed on every load, and only the chips
// you have actually applied sit on the page.
//
// The four axes are separate on purpose (format, audience, genre, story type):
// format and genres are real AniList Media fields, the audience labels are
// tags, and AniList has no demographic field at all. See app/taxonomy.py.
//
// React concepts:
//   useSearchParams -> filter state lives in the URL, so it is shareable
//   useState        -> the payload and whether the filter sheet is open
//   useEffect       -> refetch when any facet changes
import { useEffect, useState } from "react";
import { useDispatch } from "react-redux";
import { useSearchParams } from "react-router-dom";
import { browseTitles } from "../api/catalog";
import { TitleRow } from "../components/TitleRow";
import { TitleCard } from "../components/TitleCard";
import { useAuth } from "../hooks/useAuth";
import { LoadingBar } from "../components/LoadingBar";
import { withViewTransition } from "../hooks/useViewTransition";
import { toggleWatchlistItem } from "../store/librarySlice";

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
  const [sheetOpen, setSheetOpen] = useState(false);
  const { user } = useAuth();
  const dispatch = useDispatch();

  const active = Object.fromEntries(FACETS.map((key) => [key, params.get(key) || ""]));
  const sort = params.get("sort") || "popularity";
  // The provider tiles on the three landings link here with ?provider=<key>, so
  // one service's catalogue is the same page with one more filter on it.
  const provider = params.get("provider") || "";
  const applied = [...FACETS.filter((key) => active[key]), ...(provider ? ["provider"] : [])];
  const activeCount = applied.length;

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    browseTitles({ ...active, provider, sort })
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
    // One dependency per facet: the object above is rebuilt on every render.
  }, [active.format, active.demographic, active.genre, active.story, provider, sort]);

  // The sheet is a dialog: Escape closes it and the page behind it holds still.
  useEffect(() => {
    if (!sheetOpen) return undefined;
    function onKey(event) {
      if (event.key === "Escape") setSheetOpen(false);
    }
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [sheetOpen]);

  function writeParams(next) {
    // A filter change replaces the results in place. The cross-fade shows that
    // something changed, and the scroll reset puts the new results at the top
    // instead of leaving the reader halfway down the old page.
    withViewTransition(() => {
      setParams(Object.fromEntries(Object.entries(next).filter(([, value]) => value)));
    });
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  function setFacet(key, value) {
    const next = { ...active, [key]: active[key] === value ? "" : value };
    if (key === "provider") next.provider = provider === value ? "" : value;
    else next.provider = provider;
    if (sort !== "popularity") next.sort = sort;
    writeParams(next);
  }

  function clearAll() {
    writeParams(sort === "popularity" ? {} : { sort });
  }

  function changeSort(value) {
    const next = { ...active };
    if (value !== "popularity") next.sort = value;
    writeParams(next);
  }

  // Before the store existed this function had to walk the whole payload and
  // patch in_watchlist on every copy of the card. Now the store holds that flag
  // once, so one dispatch is enough.
  function toggleWatchlist(item, inList) {
    if (!user) {
      onNeedAuth();
      return;
    }
    dispatch(toggleWatchlistItem({ titleId: item.id, inList, item }));
  }

  const groups = data?.groups || [];
  const labelFor = (key, value) => {
    // The provider name comes from the API with the results, so the chip reads
    // "Crunchyroll" rather than the key the URL carries.
    if (key === "provider") return data?.provider_label || value;
    const group = groups.find((entry) => entry.key === key);
    const match = group?.values.find((entry) => entry.value === value);
    return match?.label || value;
  };

  return (
    <main className="browse-page">
      <LoadingBar active={loading} />

      <div className="browse-bar">
        <button
          type="button"
          className="btn btn--glass browse-filters-toggle"
          aria-expanded={sheetOpen}
          onClick={() => setSheetOpen(true)}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 6h16M7 12h10M10 18h4" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" />
          </svg>
          Filters
          {activeCount > 0 && <span className="browse-badge">{activeCount}</span>}
        </button>

        {activeCount > 0 && (
          <div className="browse-applied">
            {applied.map((key) => (
              <button
                key={key}
                type="button"
                className="chip chip--active browse-applied__chip"
                onClick={() => setFacet(key, active[key])}
                aria-label={`Remove ${labelFor(key, active[key])} filter`}
              >
                {labelFor(key, active[key])}
                <span aria-hidden="true">×</span>
              </button>
            ))}
            <button type="button" className="chip chip--clear" onClick={clearAll}>
              Clear all
            </button>
          </div>
        )}

        <label className="browse-sort">
          <span className="browse-sort__label">Sort</span>
          <select value={sort} onChange={(event) => changeSort(event.target.value)}>
            {SORTS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {activeCount > 0 ? (
        <section className="rows browse-results">
          <header className="row__head">
            <div>
              <h2>{loading ? "Filtering…" : `${data?.total ?? 0} ${data?.total === 1 ? "title" : "titles"}`}</h2>
              <p className="row__subtitle">
                {applied.map((key) => labelFor(key, active[key])).join(" · ")}
              </p>
            </div>
          </header>
          <div className="browse-results__grid">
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
              Nothing matches that combination.{" "}
              <button type="button" className="link-inline" onClick={clearAll}>
                Clear the filters
              </button>
              .
            </p>
          )}
        </section>
      ) : (
        <div className="rows">
          {(data?.rows || []).map((row) => (
            <TitleRow
              key={row.key}
              row={row}
              onToggleWatchlist={toggleWatchlist}
              signedIn={Boolean(user)}
            />
          ))}
          {loading && !data && <p className="browse-empty">Loading the catalogue…</p>}
        </div>
      )}

      {sheetOpen && (
        <div className="filters-overlay" role="presentation" onClick={() => setSheetOpen(false)}>
          <aside
            className="filters-sheet"
            role="dialog"
            aria-modal="true"
            aria-label="Filters"
            onClick={(event) => event.stopPropagation()}
          >
            <header className="filters-sheet__head">
              <h2>Filters</h2>
              <button type="button" className="filters-sheet__close" aria-label="Close filters" onClick={() => setSheetOpen(false)}>
                ×
              </button>
            </header>

            <div className="filters-sheet__body">
              {groups.map((group) => (
                <div key={group.key} className="browse-group">
                  <div className="browse-group__head">
                    <span className="browse-group__label">{group.label}</span>
                    {group.key === "demographic" && group.untagged > 0 && (
                      <span className="browse-group__note">
                        {group.untagged} {group.untagged === 1 ? "title has" : "titles have"} no audience label,
                        so they sit outside every audience
                      </span>
                    )}
                  </div>
                  <div className="browse-chips">
                    {group.values.map((value) => {
                      const isActive = active[group.key] === value.value;
                      return (
                        <button
                          key={value.value}
                          type="button"
                          aria-pressed={isActive}
                          className={`chip browse-chip${isActive ? " chip--active" : ""}`}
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
            </div>

            <footer className="filters-sheet__foot">
              {activeCount > 0 && (
                <button type="button" className="chip chip--clear" onClick={clearAll}>
                  Clear all
                </button>
              )}
              <button type="button" className="btn btn--primary" onClick={() => setSheetOpen(false)}>
                {loading ? "Filtering…" : `Show ${data?.total ?? 0} ${data?.total === 1 ? "title" : "titles"}`}
              </button>
            </footer>
          </aside>
        </div>
      )}
    </main>
  );
}
