// src/components/LiveActivity.jsx
//
// React concepts:
//   useLiveRoom (our hook) -> the socket connection
//   useState               -> the list of toasts on screen
//   useEffect              -> removes a toast 7s after it arrives
//
// This is the "someone just did something" feed that runs on every page, so it
// listens to the `lobby` room instead of a title room.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useLiveRoom } from "../hooks/useLiveRoom";

let toastId = 0;

export function LiveActivity() {
  const [toasts, setToasts] = useState([]);

  const connected = useLiveRoom(["lobby"], (event) => {
    if (event.type !== "activity") return;
    const id = ++toastId;
    setToasts((current) => [...current.slice(-2), { id, text: event.text, slug: event.slug, accent: event.accent }]);
    // Auto-remove: the timer lives outside the state update on purpose.
    setTimeout(() => {
      setToasts((current) => current.filter((toast) => toast.id !== id));
    }, 7000);
  });

  useEffect(() => {
    // Nothing to subscribe to; this effect only exists to show how a component
    // can react to a changing value. The dot turns amber while reconnecting.
    document.body.dataset.live = connected ? "on" : "off";
  }, [connected]);

  if (toasts.length === 0) return null;

  return (
    <div className="toasts">
      {toasts.map((toast) => (
        <Link to={toast.slug ? `/title/${toast.slug}` : "/"} key={toast.id} className="toast">
          <span className="toast__dot" style={{ background: toast.accent || "#ff3d5a" }} />
          <span>{toast.text}</span>
          <span className="toast__live">live</span>
        </Link>
      ))}
    </div>
  );
}
