// src/pages/NotFoundPage.jsx
//
// A wrong URL used to render the home page with a 404 status: a broken link
// looked like a working page. This is the screen that says otherwise, with the
// four places worth going instead.
import { useEffect } from "react";
import { Link, useLocation } from "react-router-dom";

const WAYS_BACK = [
  { to: "/", label: "Home" },
  { to: "/browse", label: "Browse the catalogue" },
  { to: "/airing", label: "This week's episodes" },
  { to: "/search", label: "Search" },
];

export function NotFoundPage() {
  const { pathname } = useLocation();

  useEffect(() => {
    document.title = "Page not found - Kitsune";
  }, []);

  return (
    <main className="notfound">
      <p className="notfound__eyebrow">404</p>
      <h1>That page does not exist</h1>
      <p className="notfound__text">
        Nothing lives at <code>{pathname}</code>. The link may be old, or the title may have been
        renamed in the catalogue.
      </p>
      <div className="notfound__links">
        {WAYS_BACK.map((way) => (
          <Link key={way.to} to={way.to} className="btn btn--ghost">
            {way.label}
          </Link>
        ))}
      </div>
    </main>
  );
}
