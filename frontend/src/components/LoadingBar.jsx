// src/components/LoadingBar.jsx
//
// A thin bar under the header while the next content is on its way.
//
// It waits 180ms before appearing: on a fast connection nothing flashes, and on
// a slow one the reader can see that something is happening instead of a page
// that looks frozen.
//
// React concepts: useState + useEffect with a timer, cleared on unmount and
// whenever `active` changes.
import { useEffect, useState } from "react";

export function LoadingBar({ active }) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (!active) {
      setVisible(false);
      return undefined;
    }
    const timer = setTimeout(() => setVisible(true), 180);
    return () => clearTimeout(timer);
  }, [active]);

  if (!visible) return null;
  return (
    <div className="loading-bar" role="progressbar" aria-label="Loading">
      <span />
    </div>
  );
}
