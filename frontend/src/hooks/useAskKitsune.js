// src/hooks/useAskKitsune.js
//
// React concepts:
//   useState    -> the answer, the intro text as it streams in, loading, error
//   useRef      -> a request counter, so a slow earlier answer cannot overwrite
//                  a newer one
//   useCallback -> ask() keeps the same identity between renders
//   useEffect   -> fetch the quota status once, when the page opens
import { useCallback, useEffect, useRef, useState } from "react";
import { askKitsune, fetchAssistantStatus, streamKitsune } from "../api/assistant";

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
  const [streamedIntro, setStreamedIntro] = useState("");
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const requestId = useRef(0);

  useEffect(() => {
    fetchAssistantStatus().then(setStatus);
  }, []);

  const ask = useCallback(async (question) => {
    const text = question.trim();
    if (text.length < 3) {
      setError('Ask a little more than that - for example "dark thriller under 25 episodes".');
      return;
    }
    const id = ++requestId.current;
    setLoading(true);
    setError(null);
    setAnswer(null);
    setStreamedIntro("");

    // An error that arrives as an event, not as a failed request, still means
    // the stream could not answer. Remember it so the plain endpoint below
    // gets its one try, exactly as it does for a dropped connection.
    let inBandError = null;

    try {
      await streamKitsune(text, readSessionId(), (event) => {
        if (id !== requestId.current) return;
        if (event.type === "delta") {
          // The intro sentence arrives token by token; show it immediately.
          setStreamedIntro((current) => current + event.text);
        } else if (event.type === "reset") {
          // That provider died mid-sentence; the next one starts from scratch.
          setStreamedIntro("");
        } else if (event.type === "done") {
          setAnswer(event.answer);
          setStatus((current) =>
            current ? { ...current, remaining: event.answer.remaining } : current
          );
        } else if (event.type === "error") {
          inBandError = event.message || "The assistant could not answer just now.";
        }
      });
      if (inBandError) throw new Error(inBandError);
    } catch (requestError) {
      // The stream can fail on its own - a proxy that buffers events, a dropped
      // connection, a server error mid-answer. The plain endpoint answers the
      // same question from the same catalogue, so the page asks it once before
      // it shows an error. One retry, never a loop.
      if (id === requestId.current) {
        try {
          const fallback = await askKitsune(text, readSessionId());
          if (id === requestId.current) {
            setAnswer(fallback);
            setStatus((current) =>
              current ? { ...current, remaining: fallback.remaining } : current
            );
            setError(null);
          }
        } catch (fallbackError) {
          if (id === requestId.current) {
            setError(fallbackError.message || requestError.message || "The assistant could not answer just now.");
          }
        }
      }
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, []);

  return { answer, streamedIntro, status, loading, error, ask };
}
