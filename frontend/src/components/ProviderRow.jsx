// src/components/ProviderRow.jsx
//
// The row of streaming services under a landing's hero: which services carry
// the titles on this shelf, and how many. Each tile opens the catalogue filtered
// to that service, which is the same list the title page links out to.
//
// The marks are the providers' own, served by JustWatch, and every tile points
// at the provider's own page - the same rule the watch panel follows. Nothing
// here imitates another site's branding.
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
            <span className="provider-tile__icon">
              {provider.icon ? (
                <img src={provider.icon} alt="" loading="lazy" width="26" height="26" />
              ) : (
                provider.provider.slice(0, 1)
              )}
            </span>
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
