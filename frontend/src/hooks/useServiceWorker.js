// src/hooks/useServiceWorker.js
//
// Registers the service worker and tells the page when a new build is waiting.
//
// The sequence worth knowing:
//   install  -> the new worker caches the shell and then WAITS, because
//               swapping the worker out from under an open tab is rude;
//   the page -> notices the waiting worker and offers "Reload";
//   Reload   -> posts SKIP_WAITING, the new worker activates, and the one
//               controllerchange event we caused reloads the tab once.
//
// React concepts: useEffect owns the registration and its listeners; useRef
// holds the waiting worker so a re-render does not lose it.
import { useCallback, useEffect, useRef, useState } from "react";

const UPDATE_CHECK_MS = 30 * 60 * 1000;

export function useServiceWorker() {
  const [updateReady, setUpdateReady] = useState(false);
  const waitingRef = useRef(null);

  useEffect(() => {
    if (!("serviceWorker" in navigator)) return undefined;
    // In dev the bundle is rebuilt on every save; a cache in front of it would
    // serve yesterday's code. Production only.
    if (import.meta.env.DEV) return undefined;

    // A reload is only warranted when this tab was already controlled: the
    // first install also fires controllerchange, and reloading then would be
    // a surprise page refresh for a brand new visitor.
    const hadController = Boolean(navigator.serviceWorker.controller);
    let reloading = false;

    function onControllerChange() {
      if (!hadController || reloading) return;
      reloading = true;
      window.location.reload();
    }
    navigator.serviceWorker.addEventListener("controllerchange", onControllerChange);

    let interval;
    let cancelled = false;

    function noteWaiting(registration) {
      if (!registration || !registration.waiting || !navigator.serviceWorker.controller) return;
      waitingRef.current = registration.waiting;
      setUpdateReady(true);
    }

    navigator.serviceWorker
      .register("/service-worker.js", { scope: "/", updateViaCache: "none" })
      .then((registration) => {
        if (cancelled) return;
        noteWaiting(registration);
        registration.addEventListener("updatefound", () => {
          const installing = registration.installing;
          if (!installing) return;
          installing.addEventListener("statechange", () => {
            if (installing.state === "installed") noteWaiting(registration);
          });
        });
        // A tab left open for days should still notice a deploy.
        interval = setInterval(() => registration.update().catch(() => {}), UPDATE_CHECK_MS);
        const onVisible = () => {
          if (document.visibilityState === "visible") registration.update().catch(() => {});
        };
        document.addEventListener("visibilitychange", onVisible);
        registration._onVisible = onVisible;
      })
      .catch(() => {
        // No service worker (private mode, an old browser): the site still works.
      });

    return () => {
      cancelled = true;
      clearInterval(interval);
      navigator.serviceWorker.removeEventListener("controllerchange", onControllerChange);
    };
  }, []);

  const applyUpdate = useCallback(() => {
    waitingRef.current?.postMessage({ type: "SKIP_WAITING" });
  }, []);

  return { updateReady, applyUpdate };
}
