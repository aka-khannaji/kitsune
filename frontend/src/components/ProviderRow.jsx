// src/components/ProviderRow.jsx
//
// The row of streaming services under a landing's hero: which services carry
// the titles on this shelf, and how many. Each tile opens the catalogue filtered
// to that service, which is the same list the title page links out to.
//
// The tiles carry the service's own mark, fetched from the service's published
// brand asset and stored under public/brands. A where-to-watch row naming the
// services it links to is ordinary nominative use; the marks are not ours and
// nothing here suggests an affiliation. A service with no asset on hand falls
// back to its initial on a neutral tile rather than borrowing a lookalike.
import { Link } from "react-router-dom";

// provider_key -> the mark in public/brands. Keys come from the catalogue's own
// provider rows, so a new service shows up as a letter tile until its asset is
// added here.
const MARKS = {
  netflix: { src: "/brands/netflix.svg", name: "Netflix" },
  crunchyroll: { src: "/brands/crunchyroll.svg", name: "Crunchyroll" },
  amazoncrunchyroll: { src: "/brands/crunchyroll.svg", name: "Crunchyroll" },
  amazonimdbtv: { src: "/brands/prime-video.svg", name: "Prime Video", wide: true },
  amazonanimetimes: { src: "/brands/prime-video.svg", name: "Prime Video", wide: true },
  sonyliv: { src: "/brands/sonyliv.png", name: "SonyLIV" },
};

// Two provider keys can carry the same mark (Crunchyroll and its Amazon
// channel). Their row shows one tile per service, so the marks are grouped and
// the counts added, which is also the honest number: "Crunchyroll" means both
// places it is available.
function groupByMark(providers) {
  const groups = [];
  const seen = new Map();
  for (const provider of providers) {
    const mark = MARKS[provider.provider_key];
    const key = mark ? mark.name : provider.provider;
    const existing = seen.get(key);
    if (existing) {
      existing.count += provider.count;
      continue;
    }
    const group = {
      key: provider.provider_key,
      name: mark ? mark.name : provider.provider,
      src: mark ? mark.src : null,
      wide: Boolean(mark && mark.wide),
      count: provider.count,
    };
    seen.set(key, group);
    groups.push(group);
  }
  return groups;
}

export function ProviderRow({ providers, label = "Streaming on" }) {
  if (!providers || providers.length === 0) return null;

  return (
    <section className="provider-row" aria-label={label}>
      <div className="row__head">
        <h2>{label}</h2>
      </div>
      <div className="provider-row__track">
        {groupByMark(providers).map((group) => (
          <Link
            key={group.key}
            to={`/browse?provider=${encodeURIComponent(group.key)}`}
            className={`provider-tile${group.wide ? " provider-tile--wide" : ""}`}
            title={`${group.name} - ${group.count} ${group.count === 1 ? "title" : "titles"}`}
            aria-label={`${group.name}: ${group.count} ${group.count === 1 ? "title" : "titles"}`}
          >
            {group.src ? (
              <img src={group.src} alt="" loading="lazy" />
            ) : (
              <span className="provider-tile__letter" aria-hidden="true">
                {group.name.slice(0, 1)}
              </span>
            )}
          </Link>
        ))}
      </div>
    </section>
  );
}
