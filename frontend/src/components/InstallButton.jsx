// src/components/InstallButton.jsx
//
// The install control. It exists only when the browser says the app can be
// installed, so nobody is offered an install that would fail.
//
// Android/Chrome: the browser fires beforeinstallprompt and we call prompt()
// from this click. iOS Safari never fires it - installing there is Share ->
// Add to Home Screen - so on an iPhone the same button opens two short steps
// instead of pretending to install anything.
import { useState } from "react";
import { useInstall } from "../hooks/useInstall";

export function InstallButton() {
  const { canInstall, iosHint, install } = useInstall();
  const [showSteps, setShowSteps] = useState(false);

  if (!canInstall && !iosHint) return null;

  if (canInstall) {
    return (
      <button type="button" className="nav__install" onClick={() => install()}>
        Install
      </button>
    );
  }

  return (
    <>
      <button type="button" className="nav__install" onClick={() => setShowSteps(true)}>
        Install
      </button>
      {showSteps && (
        <div className="install-sheet" role="dialog" aria-modal="true" aria-label="Add Kitsune to your home screen">
          <div className="install-sheet__card">
            <h2>Add Kitsune to your home screen</h2>
            <ol>
              <li>
                Tap the <strong>Share</strong> button in Safari's toolbar.
              </li>
              <li>
                Scroll down and tap <strong>Add to Home Screen</strong>.
              </li>
            </ol>
            <p className="muted">It then opens full screen, with the fox icon, like any other app.</p>
            <button type="button" className="btn btn--primary" onClick={() => setShowSteps(false)}>
              Got it
            </button>
          </div>
        </div>
      )}
    </>
  );
}
