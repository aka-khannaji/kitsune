// src/hooks/useOnline.js
//
// Whether the browser thinks it has a network. navigator.onLine is not the
// whole truth (it can be true on a captive portal), so anything that fails to
// load still has its own error state - this hook is for the explanation, not
// for the retry logic.
import { useEffect, useState } from "react";

export function useOnline() {
  const [online, setOnline] = useState(() =>
    typeof navigator === "undefined" ? true : navigator.onLine
  );

  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);

  return online;
}
