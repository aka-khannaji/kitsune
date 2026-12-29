// src/hooks/useHome.js
//
// React concepts:
//   useState  -> three pieces of state: data, loading, error
//   useEffect -> fetch when the page mounts, and again when `reload` is bumped
//
// The `cancelled` flag matters: if the user navigates away before the request
// finishes, React would warn about setting state on an unmounted component.
import { useCallback, useEffect, useState } from "react";
import { fetchHome } from "../api/catalog";

// The server writes the home payload into the HTML so the first paint does not
// wait for a second round trip (see _inject_home_payload in backend/app/main.py).
// Reading it here means the hero image is on screen while the bundle is still
// evaluating, which is most of the LCP win.
function inlineHomePayload() {
  if (typeof document === "undefined") return null;
  const node = document.getElementById("kitsune-home");
  if (!node) return null;
  try {
    return JSON.parse(node.textContent || "null");
  } catch {
    return null;
  }
}

const INLINE_HOME = inlineHomePayload();

// A cold database answers the first request with a 500; two retries with a
// short backoff turn that into a slow load instead of an error page.
const RETRY_DELAYS = [600, 1800];

export function useHome(user) {
  const [data, setData] = useState(INLINE_HOME);
  const [loading, setLoading] = useState(!INLINE_HOME);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    // The inline payload is the whole first load: no fetch, no flash - but it
    // is the signed-out payload, because the HTML request carries no token. As
    // soon as we know someone is signed in, fetch their own home: Continue
    // watching, Because you watched and My list only exist per member.
    if (INLINE_HOME && reloadKey === 0 && !user) return undefined;
    setLoading(true);

    const attempt = (index) =>
      fetchHome()
        .then((payload) => {
          if (cancelled) return;
          setData(payload);
          setError(null);
          setLoading(false);
        })
        .catch((err) => {
          if (cancelled) return;
          if (index < RETRY_DELAYS.length) {
            // Still cold: hold the skeleton and try again shortly.
            setTimeout(() => {
              if (!cancelled) attempt(index + 1);
            }, RETRY_DELAYS[index]);
            return;
          }
          setError(err.message);
          setLoading(false);
        });

    attempt(0);
    return () => {
      cancelled = true;
    };
  }, [reloadKey, user]);

  const reload = useCallback(() => setReloadKey((n) => n + 1), []);

  return { data, loading, error, reload };
}
