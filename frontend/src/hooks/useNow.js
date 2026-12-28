// src/hooks/useNow.js
//
// A ticking clock for countdowns. One interval for the whole page, cleared on
// unmount, so a list of twenty countdowns still costs one timer.
//
// React concept: useState + useEffect - the effect owns the interval and the
// cleanup function stops it.
import { useEffect, useState } from "react";

export function useNow(intervalMs = 30000) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);

  return now;
}
