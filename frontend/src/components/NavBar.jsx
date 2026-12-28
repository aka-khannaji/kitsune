// src/components/NavBar.jsx
//
// React concepts:
//   useState + useEffect -> track page scroll and swap the nav background
//   useNavigate          -> react-router's way to change the URL from code
//   NavLink              -> <a> that knows when it is the active page
//   useAuth()            -> our own hook, reads the logged-in user from context
import { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { InstallButton } from "./InstallButton";
import { initials } from "../utils/format";

function FoxMark() {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className="fox-mark">
      <path
        d="M4 6l7 4h10l7-4-2 11-10 11L6 17 4 6z"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinejoin="round"
      />
      <circle cx="12" cy="15" r="1.6" fill="currentColor" />
      <circle cx="20" cy="15" r="1.6" fill="currentColor" />
    </svg>
  );
}

export function NavBar({ onOpenAuth }) {
  const [scrolled, setScrolled] = useState(false);
  const [query, setQuery] = useState("");
  const { user, signOut } = useAuth();
  const navigate = useNavigate();

  // Scroll listener: one effect, cleaned up on unmount so the handler does not
  // keep firing after the nav is gone.
  useEffect(() => {
    function onScroll() {
      setScrolled(window.scrollY > 40);
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  function submitSearch(event) {
    event.preventDefault();
    const trimmed = query.trim();
    if (trimmed) navigate(`/search?q=${encodeURIComponent(trimmed)}`);
  }

  return (
    <header className={`nav ${scrolled ? "nav--solid" : ""}`}>
      <Link to="/" className="nav__brand">
        <FoxMark />
        <span>KITSUNE</span>
      </Link>

      <nav className="nav__links">
        <NavLink to="/" end>
          Home
        </NavLink>
        <NavLink to="/browse">Browse</NavLink>
        <NavLink to="/airing">Airing</NavLink>
        <NavLink to="/ask">Ask Kitsune</NavLink>
        <NavLink to="/my-list">My list</NavLink>
      </nav>

      <form className="nav__search" onSubmit={submitSearch} role="search">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="6.5" fill="none" stroke="currentColor" strokeWidth="2" />
          <path d="M16 16l4.5 4.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search anime"
          aria-label="Search anime"
        />
      </form>

      <div className="nav__right">
        <span className="nav__region" title="Streaming availability region">
          IN
        </span>
        <InstallButton />
        {user ? (
          <div className="nav__account">
            <span className="avatar" style={{ background: user.accent }}>
              {initials(user.display_name)}
            </span>
            <div className="nav__menu">
              <p className="nav__menu-name">{user.display_name}</p>
              <Link to="/my-list">My list</Link>
              <button type="button" onClick={signOut}>
                Sign out
              </button>
            </div>
          </div>
        ) : (
          <button type="button" className="btn btn--ghost btn--small" onClick={onOpenAuth}>
            Sign in
          </button>
        )}
      </div>
    </header>
  );
}
