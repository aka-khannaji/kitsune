// src/components/OfflineBanner.jsx
//
// One line, only while the connection is down, saying what still works and
// what does not. The catalogue you have already opened is served from the
// cache; Ask Kitsune, signing in and rating all need the network.
import { useOnline } from "../hooks/useOnline";

export function OfflineBanner() {
  const online = useOnline();
  if (online) return null;

  return (
    <div className="offline-bar" role="status">
      <strong>You are offline.</strong> Pages you have already opened still work. Ask Kitsune, signing in
      and rating need a connection.
    </div>
  );
}
