// src/components/ProviderRow.jsx
//
// The row of streaming services under a landing's hero: which services carry
// the titles on this shelf, and how many. Each tile opens the catalogue filtered
// to that service, which is the same list the title page links out to.
//
// The tiles carry the service's name in text and nothing else. Their logos are
// their trademarks, and a row of them on this site would read as an affiliation
// that does not exist; a name and a count say the same thing and borrow nothing.
// Every tile still opens the provider's own catalogue page on this site first.
import { Link } from "react-router-dom";

export function ProviderRow({ providers, label = "Streaming on" }) {
  if (!providers || providers.length === 0) return null;

  return (
    <section className="provider-row" aria-label={label}>
      <p className="provider-row__label">{label}</p>
      <div className="provider-row__track">
        {providers.map((provider) => (
          <Link
            key={provider.provider_key}
            to={`/browse?provider=${encodeURIComponent(provider.provider_key)}`}
            className="provider-tile"
          >
            <span className="provider-tile__text">
              <strong>{provider.provider}</strong>
              <small>
                {provider.count} {provider.count === 1 ? "title" : "titles"}
              </small>
            </span>
          </Link>
        ))}
      </div>
    </section>
  );
}
