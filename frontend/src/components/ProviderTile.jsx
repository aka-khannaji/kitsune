// src/components/ProviderTile.jsx
//
// React concepts: props + a plain anchor. Streaming links always open in a new
// tab with rel="noreferrer", and only ever point at the provider's own page.
export function ProviderTile({ offer }) {
  const price =
    offer.price !== null && offer.price !== undefined
      ? `₹${Math.round(offer.price)}`
      : offer.monetization === "FLATRATE"
      ? "Included"
      : "Free";

  return (
    <a
      className="provider"
      href={offer.url || "#"}
      target="_blank"
      rel="noopener noreferrer"
      title={`${offer.provider} - official ${offer.monetization.toLowerCase()} listing`}
    >
      <span className="provider__icon">
        {offer.icon ? <img src={offer.icon} alt="" loading="lazy" /> : offer.provider.slice(0, 1)}
      </span>
      <span className="provider__text">
        <strong>{offer.provider}</strong>
        <small>{price}</small>
      </span>
      <span className="provider__arrow" aria-hidden="true">
        ↗
      </span>
    </a>
  );
}
