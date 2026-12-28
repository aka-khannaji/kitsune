// src/hooks/useInstall.js
//
// Install state for the "install this app" control.
//
// Chrome and Edge fire `beforeinstallprompt` when the site meets their own
// installability criteria; we hold the event and call prompt() from a real
// click, which is the only moment the browser allows. Safari on iOS has no
// prompt at all: there the honest thing is to tell people where the button is
// (Share -> Add to Home Screen) instead of showing a control that does nothing.
//
// React concepts: useEffect adds window listeners, useState holds the state
// they change.
import { useCallback, useEffect, useState } from "react";

function isStandalone() {
  if (typeof window === "undefined") return false;
  const modes = ["standalone", "fullscreen", "minimal-ui"];
  return (
    modes.some((mode) => window.matchMedia?.(`(display-mode: ${mode})`).matches) ||
    window.navigator.standalone === true
  );
}

function isIos() {
  if (typeof navigator === "undefined") return false;
  const ua = navigator.userAgent || "";
  const touchMac = /Macintosh/.test(ua) && navigator.maxTouchPoints > 1; // iPadOS 13+ reports a Mac
  return /iPad|iPhone|iPod/.test(ua) || touchMac;
}

export function useInstall() {
  const [promptEvent, setPromptEvent] = useState(null);
  const [installed, setInstalled] = useState(() => isStandalone());

  useEffect(() => {
    function onBeforeInstall(event) {
      // Without preventDefault Chrome shows its own mini-infobar; we would
      // rather offer one quiet control in our own nav.
      event.preventDefault();
      setPromptEvent(event);
    }
    function onInstalled() {
      setInstalled(true);
      setPromptEvent(null);
    }
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  const install = useCallback(async () => {
    if (!promptEvent) return "unavailable";
    promptEvent.prompt();
    const choice = await promptEvent.userChoice.catch(() => ({ outcome: "dismissed" }));
    setPromptEvent(null); // the event can only be used once
    return choice?.outcome || "dismissed";
  }, [promptEvent]);

  return {
    canInstall: Boolean(promptEvent) && !installed,
    iosHint: isIos() && !installed,
    installed,
    install,
  };
}
