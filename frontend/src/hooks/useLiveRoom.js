// src/hooks/useLiveRoom.js
//
// React concepts:
//   useRef     -> keeps the latest onEvent callback without re-opening the
//                 socket every time the parent re-renders (a ref is a box that
//                 survives renders but does not trigger one)
//   useEffect  -> owns the WebSocket lifecycle: open on mount, close on unmount
//   useState   -> "is the socket connected right now?" for the UI dot
//
// Why a custom hook: three different components need a live connection, and the
// connect / reconnect / cleanup logic should exist exactly once.
import { useEffect, useRef, useState } from "react";
import { API_BASE, getToken } from "../api/client";

export function useLiveRoom(rooms, onEvent) {
  const [connected, setConnected] = useState(false);
  const handlerRef = useRef(onEvent);

  // Keep the ref pointing at the newest callback after every render.
  useEffect(() => {
    handlerRef.current = onEvent;
  }, [onEvent]);

  // A stable string key: the effect only re-runs when the rooms actually change.
  const roomKey = rooms.join(",");

  useEffect(() => {
    let socket = null;
    let retryTimer = null;
    let closedByUs = false;

    function connect() {
      // Same-origin by default. With VITE_API_BASE set, the socket follows the
      // API host instead of the page host.
      const base = API_BASE || window.location.origin;
      const url = new URL(base.startsWith("http") ? base : window.location.origin);
      const protocol = url.protocol === "https:" ? "wss" : "ws";
      const token = getToken();
      const query = `rooms=${encodeURIComponent(roomKey)}${token ? `&token=${token}` : ""}`;
      socket = new WebSocket(`${protocol}://${url.host}/ws?${query}`);

      socket.onopen = () => setConnected(true);
      socket.onmessage = (message) => {
        const event = JSON.parse(message.data);
        if (handlerRef.current) handlerRef.current(event);
      };
      socket.onclose = () => {
        setConnected(false);
        // Simple reconnect: try again in 2s unless this unmount closed it.
        if (!closedByUs) retryTimer = setTimeout(connect, 2000);
      };
    }

    connect();

    // Cleanup function: React runs this when the component unmounts or when
    // roomKey changes. Without it you leak sockets on every navigation.
    return () => {
      closedByUs = true;
      clearTimeout(retryTimer);
      if (socket) socket.close();
    };
  }, [roomKey]);

  return connected;
}
