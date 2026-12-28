// src/components/TabBar.jsx
//
// The phone's main navigation. Above 860px the nav bar shows its five links and
// this bar is hidden by CSS; below that the links disappear and this is the only
// way around the app - which is why it carries the five destinations the nav
// carries, with Search instead of a hidden search field.
//
// It is a real tab bar rather than a collapsed menu: always visible, one tap to
// anywhere, the active tab lit, thumb-reachable at the bottom of the screen and
// clear of the home indicator on an iPhone.
//
// React concepts:
//   NavLink -> a link that knows whether it is the current page, so the active
//              state comes from the router instead of from our own bookkeeping
import { NavLink } from "react-router-dom";

function GridIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <rect x="3.5" y="3.5" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <rect x="13.5" y="3.5" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <rect x="3.5" y="13.5" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <rect x="13.5" y="13.5" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.7" />
    </svg>
  );
}

function CalendarIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <rect x="3.5" y="5" width="17" height="15.5" rx="2.4" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <path d="M3.5 9.5h17M8 3.5v3M16 3.5v3" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      <circle cx="8.4" cy="13.4" r="1.15" fill="currentColor" />
      <circle cx="12" cy="13.4" r="1.15" fill="currentColor" />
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

function BookmarkIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M6.5 4.5h11a1 1 0 011 1v14.2l-6.5-4.1-6.5 4.1V5.5a1 1 0 011-1z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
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

const TABS = [
  { to: "/browse", label: "Browse", Icon: GridIcon },
  { to: "/airing", label: "Airing", Icon: CalendarIcon },
  { to: "/ask", label: "Ask", Icon: SparkIcon },
  { to: "/my-list", label: "My list", Icon: BookmarkIcon },
  { to: "/search", label: "Search", Icon: SearchIcon },
];

export function TabBar() {
  return (
    <nav className="tabbar" aria-label="Main">
      {TABS.map(({ to, label, Icon }) => (
        <NavLink
          key={to}
          to={to}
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
