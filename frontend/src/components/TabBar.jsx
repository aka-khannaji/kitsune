// src/components/TabBar.jsx
//
// The phone's main navigation: Home, Movies, Shows, Anime, Search. Above 860px
// the header shows the same destinations in its pill and this bar is hidden by
// CSS; below that this is the only way around the app.
//
// Browse (with its filter drawer), Airing, Ask and My list are one tap away in
// the header's menu sheet. Five is what fits a thumb without shrinking the
// labels, and these five are the ones a streaming service is browsed by.
//
// It is a real tab bar rather than a collapsed menu: always visible, one tap to
// anywhere, the active tab lit, thumb-reachable at the bottom of the screen and
// clear of the home indicator on an iPhone.
//
// React concepts:
//   NavLink -> a link that knows whether it is the current page, so the active
//              state comes from the router instead of from our own bookkeeping
import { NavLink } from "react-router-dom";

function HomeIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M4 10.6L12 4l8 6.6V19a1 1 0 01-1 1h-4.6v-5.4H9.6V20H5a1 1 0 01-1-1z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function FilmIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <rect x="3" y="4.5" width="18" height="15" rx="2.4" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <path d="M8 4.5v15M16 4.5v15M3 9.5h5M3 14.5h5M16 9.5h5M16 14.5h5" fill="none" stroke="currentColor" strokeWidth="1.7" />
    </svg>
  );
}

function TvIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <rect x="3" y="6.5" width="18" height="12" rx="2.2" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <path d="M8.5 3.5L12 6.4l3.5-2.9" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  );
}



function SparkIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 3.5l1.7 4.6 4.8 1.7-4.8 1.7L12 16.1l-1.7-4.6L5.5 9.8l4.8-1.7z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
      <path d="M17.6 15.2l.8 2.2 2.1.8-2.1.8-.8 2.2-.8-2.2-2.1-.8 2.1-.8z" fill="currentColor" />
    </svg>
  );
}


function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="10.8" cy="10.8" r="6.3" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <path d="M15.4 15.4L20 20" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  );
}

// The five the thumb reaches for: the three landings, home, and search. Browse
// with its filters, Airing, Ask and My list sit in the header's menu sheet -
// still one tap away, without crowding the bar.
const TABS = [
  { to: "/", label: "Home", Icon: HomeIcon, end: true },
  { to: "/movie", label: "Movies", Icon: FilmIcon },
  { to: "/tv", label: "Shows", Icon: TvIcon },
  { to: "/anime", label: "Anime", Icon: SparkIcon },
  { to: "/search", label: "Search", Icon: SearchIcon },
];

export function TabBar() {
  return (
    <nav className="tabbar" aria-label="Main">
      {TABS.map(({ to, label, Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) => `tabbar__item${isActive ? " tabbar__item--active" : ""}`}
        >
          <span className="tabbar__icon">
            <Icon />
          </span>
          <span className="tabbar__label">{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
