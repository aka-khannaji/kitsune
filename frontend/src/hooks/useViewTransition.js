// src/hooks/useViewTransition.js
//
// One helper for "swap this content with a short cross-fade".
//
// The View Transitions API is built into the browser: it snapshots the page,
// runs our update, snapshots again, and animates between the two on the
// compositor. It costs no bundle weight and cannot cause layout thrash, which
// is exactly what a hand-written fade would risk.
//
// Where the API is missing (Safari, older Firefox) the update just happens:
// those browsers get the CSS fade-in on the new content instead of nothing.
//
// React concepts: none - this is a plain function the components call around
// their own state update.
export function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia
    ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
    : false;
}

export function withViewTransition(update) {
  const canAnimate =
    typeof document !== "undefined" && typeof document.startViewTransition === "function" && !prefersReducedMotion();

  if (!canAnimate) {
    update();
    return;
  }
  document.startViewTransition(() => update());
}
