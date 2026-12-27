// src/hooks/useTitle.js
//
// Same pattern as useHome, but the effect depends on `slug`, so navigating from
// one title page to another re-runs the fetch without a full page reload.
import { useEffect, useState } from "react";
import { fetchTitle } from "../api/catalog";

export function useTitle(slug) {
  const [title, setTitle] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!slug) return;
    let cancelled = false;
    setLoading(true);
    fetchTitle(slug)
      .then((payload) => {
        if (!cancelled) {
          setTitle(payload);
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
  }, [slug]);

  return { title, setTitle, loading, error };
}
