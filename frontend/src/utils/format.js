// src/utils/format.js
// Small pure helpers. No React here - easy to unit test.

export function relativeTime(isoString) {
  const then = new Date(isoString).getTime();
  const seconds = Math.max(1, Math.floor((Date.now() - then) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  return new Date(isoString).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export function compactNumber(value) {
  if (value === null || value === undefined) return "0";
  if (value < 1000) return String(value);
  if (value < 100000) return `${(value / 1000).toFixed(1).replace(/\.0$/, "")}k`;
  return `${(value / 100000).toFixed(1).replace(/\.0$/, "")}L`;
}

export function initials(name) {
  return (name || "?")
    .split(" ")
    .map((part) => part[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

export function scoreTone(score) {
  if (score >= 8) return "great";
  if (score >= 6.5) return "good";
  return "mixed";
}
