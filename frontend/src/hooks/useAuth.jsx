// src/hooks/useAuth.jsx
//
// React concepts in this file:
//   createContext + useContext -> share "who is logged in" with every component
//                                 without passing props down through five levels
//   useState                   -> the current user, and whether we have finished
//                                 checking the saved token
//   useEffect                  -> runs once on mount to ask the API "is this
//                                 saved token still valid?"
//   <AuthContext.Provider>     -> the wrapper that makes the value available
//   useDispatch                -> this is also where the Redux store learns who
//                                 is signed in: the watchlist is theirs, so it
//                                 is loaded on sign-in and cleared on sign-out
import { createContext, useContext, useEffect, useState } from "react";
import { useDispatch } from "react-redux";
import { fetchMe } from "../api/auth";
import { getToken, saveToken } from "../api/client";
import { clearLibrary, loadWatchlist } from "../store/librarySlice";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const dispatch = useDispatch();

  // Runs once after the first render. If a token is in localStorage we verify it
  // against the API; if it has expired the request 401s and we drop it.
  useEffect(() => {
    const token = getToken();
    if (!token) {
      setReady(true);
      return;
    }
    let cancelled = false;
    fetchMe()
      .then((me) => {
        if (!cancelled) setUser(me);
      })
      .catch(() => {
        saveToken(null);
      })
      .finally(() => {
        if (!cancelled) setReady(true);
      });
    return () => {
      cancelled = true; // stops the state update if the component unmounts first
    };
  }, []);

  // Whoever is signed in owns the watchlist in the store, so it is loaded when a
  // user appears (including a saved token on page load) and emptied when they
  // leave. One effect covers both cases.
  useEffect(() => {
    if (user) dispatch(loadWatchlist());
    else dispatch(clearLibrary());
  }, [user, dispatch]);

  function signIn(token, nextUser) {
    saveToken(token);
    setUser(nextUser);
  }

  function signOut() {
    saveToken(null);
    setUser(null);
  }

  const value = { user, ready, signIn, signOut };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// Any component calls useAuth() to read { user, signIn, signOut }.
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
