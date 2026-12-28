// src/components/UpdateToast.jsx
//
// Shown when a new build is cached and waiting. Nothing reloads on its own:
// the person taps, the new worker takes over, and the page refreshes once.
import { useServiceWorker } from "../hooks/useServiceWorker";

export function UpdateToast() {
  const { updateReady, applyUpdate } = useServiceWorker();
  if (!updateReady) return null;

  return (
    <div className="update-toast" role="status">
      <span>A new version of Kitsune is ready.</span>
      <button type="button" className="btn btn--primary btn--small" onClick={applyUpdate}>
        Reload
      </button>
    </div>
  );
}
