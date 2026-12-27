// src/components/WatchProviders.jsx
//
// React concepts: props only. The grouping (subscription / free / ads / rent /
// buy) is decided by the API; this component just lays it out.
//
// Legal note shown in the UI: every link is an official provider page. There is
// no torrent, mirror or unofficial stream anywhere in this project.
import { ProviderTile } from "./ProviderTile";

const GROUP_ICON = {
  flatrate: "◉",
  free: "✓",
  ads: "◐",
  rent: "₹",
  buy: "⤓",
};

export function WatchProviders({ watch }) {
  const groups = watch.groups || [];

  return (
    <section className="panel watch">
      <header className="watch__head">
        <div>
          <h2>Where to watch</h2>
          <p className="watch__sub">Official streaming options in {watch.region === "IN" ? "India" : watch.region}</p>
        </div>
        <span className="pill pill--region">{watch.region === "IN" ? "India" : watch.region}</span>
      </header>

      {groups.length === 0 && (
        <div className="watch__empty">
          <p>Not streaming legally in India right now.</p>
          <p className="muted">
            Kitsune only links to official providers. Nothing here points at a download or mirror site, so when
            there is no legal listing the block stays empty on purpose.
          </p>
        </div>
      )}

      {groups.map((group) => (
        <div className="watch__group" key={group.key}>
          <div className="watch__group-head">
            <span className={`watch__tag watch__tag--${group.key}`}>
              {GROUP_ICON[group.key] || "•"} {group.label}
            </span>
            <span className="watch__note">{group.note}</span>
          </div>
          <div className="watch__grid">
            {group.offers.map((offer) => (
              <ProviderTile key={`${group.key}-${offer.provider_key}`} offer={offer} />
            ))}
          </div>
        </div>
      ))}

      <footer className="watch__foot">
        <span>{watch.attribution}</span>
        <span>{watch.updated}</span>
      </footer>
    </section>
  );
}
