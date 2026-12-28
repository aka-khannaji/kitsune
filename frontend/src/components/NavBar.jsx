// src/components/NavBar.jsx
//
// One header for the whole app. It used to swap between a transparent bar that
// floated over the home hero and a solid bar everywhere else, which made the
// same site look like two different apps. It is now always the same solid bar,
// and the hero starts below it.
//
// React concepts:
//   useNavigate -> react-router's way to change the URL from code
//   NavLink     -> <a> that knows when it is the active page
//   useAuth()   -> our own hook, reads the logged-in user from context
import { useState } from "react";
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
  const [query, setQuery] = useState("");
  const { user, signOut } = useAuth();
  const navigate = useNavigate();

  function submitSearch(event) {
    event.preventDefault();
    const trimmed = query.trim();
    if (trimmed) navigate(`/search?q=${encodeURIComponent(trimmed)}`);
  }

  return (
    <header className="nav">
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
