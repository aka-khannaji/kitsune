// src/components/AuthPanel.jsx
//
// React concepts:
//   useState  -> mode (login or signup), every field, the error, the busy flag
//   controlled inputs -> every input's value comes from state
//   async submit -> awaits the API, then calls the parent's onSuccess
import { useState } from "react";
import { login, register } from "../api/auth";

// The seeded account, offered as one explicit action. It is not typed into the
// fields by default: a dialog that is already filled in makes every visitor who
// presses Sign in write their rating and comments as this person. A button says
// what is happening, and the note under it says the account is shared.
const DEMO_EMAIL = "aarav@kitsune.dev";
const DEMO_PASSWORD = "kitsune123";

export function AuthPanel({ onClose, onSuccess }) {
  const [mode, setMode] = useState("login");
  // Both fields start empty, and the demo account is one click away instead.
  // Pre-filling them meant anyone who opened the dialog and pressed Sign in
  // became that user, and everything they rated or commented was written as
  // them.
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result =
        mode === "login"
          ? await login(email, password)
          : await register({ email, username, displayName, password });
      onSuccess(result.token, result.user);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal" role="dialog" aria-modal="true">
      <div className="modal__card">
        <button type="button" className="modal__close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <h2>{mode === "login" ? "Sign in" : "Create account"}</h2>
        <p className="muted">
          {mode === "login"
            ? "Use the email and password you signed up with."
            : "Pick any email you own. Nothing is emailed in this demo."}
        </p>

        <form onSubmit={handleSubmit} className="modal__form">
          <label>
            Email
            <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required />
          </label>

          {mode === "signup" && (
            <>
              <label>
                Display name
                <input
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                  required
                  minLength={1}
                />
              </label>
              <label>
                Username
                <input
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  required
                  minLength={3}
                  pattern="[A-Za-z0-9._\-]+"
                />
              </label>
            </>
          )}

          <label>
            Password
            <input
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              type="password"
              required
              minLength={8}
            />
          </label>

          {mode === "login" && (
            <div className="modal__demo">
              <button
                type="button"
                className="btn btn--glass"
                onClick={() => {
                  setEmail(DEMO_EMAIL);
                  setPassword(DEMO_PASSWORD);
                  setError(null);
                }}
              >
                Use the demo account
              </button>
              <p className="muted">
                One shared demo account, so anything you rate or comment is visible to the next
                person who uses it. Create your own account below if you would rather keep it.
              </p>
            </div>
          )}

          {error && <p className="error">{error}</p>}

          <button type="submit" className="btn btn--primary" disabled={busy}>
            {busy ? "Working..." : mode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>

        <button
          type="button"
          className="link-btn"
          onClick={() => setMode(mode === "login" ? "signup" : "login")}
        >
          {mode === "login" ? "Need an account? Sign up" : "Already have an account? Sign in"}
        </button>
      </div>
    </div>
  );
}
