// src/components/Footer.jsx
// Where the data comes from, stated plainly - useful for anyone reviewing the repo.
export function Footer() {
  return (
    <footer className="footer">
      <div>
        <strong>KITSUNE</strong>
        <p className="muted">
          A portfolio project for anime fans: browse what is airing, rate what you have seen, and talk about it live.
        </p>
      </div>
      <div className="footer__meta">
        <p className="muted">Catalogue data from AniList. Streaming availability by JustWatch, India region.</p>
        <p className="muted">
          Every watch link goes to the provider's own page. Kitsune is not affiliated with any studio or platform.
        </p>
      </div>
    </footer>
  );
}
