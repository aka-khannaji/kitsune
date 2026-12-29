// src/settings/prefs.js
//
// The few preferences that change how the app behaves, kept in localStorage.
//
// Only settings the app can actually honour live here. There is no language
// switcher because there is nothing to switch, no theme picker because the shell
// is one dark theme, and no subtitle settings because Kitsune hosts no video.
// A settings screen full of switches that do nothing is worse than a short one
// that tells the truth.
const KEY = "kitsune.prefs";

export const DEFAULTS = {
  // Fewer animations, for anyone who asked their system for that or wants it here.
  reduceMotion: false,
  // How much room a rail card takes: comfortable is the default size.
  cardSize: "comfortable", // comfortable | compact
  // Whether the player page starts the trailer on arrival.
  autoplayTrailer: false,
};

export function readPrefs() {
  if (typeof window === "undefined") return { ...DEFAULTS };
  try {
    const stored = JSON.parse(window.localStorage.getItem(KEY) || "{}");
    return { ...DEFAULTS, ...stored };
  } catch {
    return { ...DEFAULTS };
  }
}

export function writePrefs(next) {
  if (typeof window === "undefined") return next;
  const merged = { ...readPrefs(), ...next };
  window.localStorage.setItem(KEY, JSON.stringify(merged));
  applyPrefs(merged);
  window.dispatchEvent(new CustomEvent("kitsune:prefs", { detail: merged }));
  return merged;
}

// The one place a preference turns into something the page can see: a class and
// a data attribute on <html>, which the CSS reads.
export function applyPrefs(prefs) {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.classList.toggle("pref-reduce-motion", Boolean(prefs.reduceMotion));
  root.dataset.cardSize = prefs.cardSize === "compact" ? "compact" : "comfortable";
}
