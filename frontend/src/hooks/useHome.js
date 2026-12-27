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

export function useHome() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchHome()
      .then((payload) => {
        if (!cancelled) {
          setData(payload);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const reload = useCallback(() => setReloadKey((n) => n + 1), []);

  return { data, loading, error, reload };
}
