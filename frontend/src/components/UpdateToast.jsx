// src/components/UpdateToast.jsx
//
// Shown when a new build is cached and waiting. Nothing reloads on its own:
// the person taps, the new worker takes over, and the page refreshes once.
import { useState } from "react";
import { useServiceWorker } from "../hooks/useServiceWorker";

const DISMISS_KEY = "kitsune.update-dismissed";

export function UpdateToast() {
  const { updateReady, applyUpdate } = useServiceWorker();
  const [dismissed, setDismissed] = useState(() => {
    try {
      return window.sessionStorage.getItem(DISMISS_KEY) === "1";
    } catch (error) {
      return false;
    }
  });

  if (!updateReady || dismissed) return null;

  function dismiss() {
    // Remembered for this tab only: a reload later still offers the update.
    try {
      window.sessionStorage.setItem(DISMISS_KEY, "1");
    } catch (error) {
      // private mode: the toast simply comes back next time
    }
    setDismissed(true);
  }

  return (
    <div className="update-toast" role="status">
      <span className="update-toast__text">A new version of Kitsune is ready.</span>
      <div className="update-toast__actions">
        <button type="button" className="btn btn--primary btn--small" onClick={applyUpdate}>
          Reload
        </button>
        <button type="button" className="update-toast__close" onClick={dismiss} aria-label="Dismiss">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
      </div>
    </div>
  );
}
