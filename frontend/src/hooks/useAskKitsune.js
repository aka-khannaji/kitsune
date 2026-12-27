// src/hooks/useAskKitsune.js
//
// React concepts:
//   useState   -> the answer, the loading flag and the error message
//   useCallback -> ask() keeps the same identity between renders, so passing it
//                  to a child component does not re-create it every time
//   useEffect  -> fetch the quota status once, when the page opens
//
// A custom hook is just a function that starts with "use" and calls other hooks.
// The page stays readable: it decides what to render, this decides what to load.
import { useCallback, useEffect, useRef, useState } from "react";
import { askKitsune, fetchAssistantStatus } from "../api/assistant";

const SESSION_KEY = "kitsune.ask.session";

// A random id for this browser, made once. The server uses it to count how often
// one visitor asks, so a single person cannot spend the whole free daily quota.
function readSessionId() {
  let id = window.localStorage.getItem(SESSION_KEY);
  if (!id) {
    id = `ask-${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
    window.localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

export function useAskKitsune() {
  const [answer, setAnswer] = useState(null);
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  // Counts requests so a slow earlier answer cannot overwrite a newer one.
  const requestId = useRef(0);

  useEffect(() => {
    fetchAssistantStatus()
      .then(setStatus)
      .catch(() => setStatus(null));
  }, []);

  const ask = useCallback(async (question) => {
    const text = question.trim();
    if (text.length < 3) {
      setError("Ask a little more than that - for example \"dark thriller under 25 episodes\".");
      return;
    }
    const id = ++requestId.current;
    setLoading(true);
    setError(null);
    try {
      const result = await askKitsune(text, readSessionId());
      if (id === requestId.current) {
        setAnswer(result);
        setStatus((current) => (current ? { ...current, remaining: result.remaining } : current));
      }
    } catch (requestError) {
      if (id === requestId.current) {
        setError(requestError.message || "The assistant could not answer just now.");
      }
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, []);

  return { answer, status, loading, error, ask };
}
