// src/components/ScrollToTop.jsx
//
// A new page starts at the top. Before this, clicking a card in "More like
// this" swapped the content but kept the scroll position, so the reader landed
// halfway down a page they had never seen and it read as a dead click.
//
// Back and forward are different: going back should return you to where you
// were. So the browser's own scroll restoration is switched off and this
// component keeps its own memory, keyed by the history entry React Router
// gives each navigation:
//
//   PUSH / REPLACE -> scroll to the top (a new destination)
//   POP            -> scroll back to the position saved for that entry
//
// React concepts: useLocation gives the current entry, useNavigationType says
// whether it arrived by a link or by the back button, and useLayoutEffect runs
// before the browser paints so the jump is never visible.
import { useLayoutEffect, useRef } from "react";
import { useLocation, useNavigationType } from "react-router-dom";

const STORE_KEY = "kitsune.scroll-positions";

function readStore() {
  try {
    return JSON.parse(window.sessionStorage.getItem(STORE_KEY) || "{}");
  } catch (error) {
    return {};
  }
}

function writeStore(store) {
  try {
    window.sessionStorage.setItem(STORE_KEY, JSON.stringify(store));
  } catch (error) {
    // private mode: positions simply are not remembered
  }
}

export function ScrollToTop() {
  const location = useLocation();
  const navigationType = useNavigationType();
  const lastKey = useRef(null);

  // Ask the browser to stop doing this itself, so the two do not fight.
  useLayoutEffect(() => {
    if ("scrollRestoration" in window.history) {
      window.history.scrollRestoration = "manual";
    }
  }, []);

  useLayoutEffect(() => {
    const store = readStore();

    // Remember where the page we are leaving was, so a back can return to it.
    if (lastKey.current) {
      store[lastKey.current] = window.scrollY;
      writeStore(store);
    }
    lastKey.current = location.key;

    if (navigationType === "POP") {
      const saved = store[location.key];
      window.scrollTo(0, typeof saved === "number" ? saved : 0);
    } else {
      window.scrollTo(0, 0);
    }
  }, [location.key, navigationType]);

  return null;
}
