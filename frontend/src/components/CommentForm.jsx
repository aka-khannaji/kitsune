// src/components/CommentForm.jsx
//
// React concepts:
//   useState            -> the textarea value, the "sending" flag, the error
//   controlled input    -> value={text} + onChange, React owns the value
//   async event handler -> awaits the parent's onSubmit, which does the POST
import { useState } from "react";

export function CommentForm({ onSubmit, signedIn, onNeedAuth }) {
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(event) {
    event.preventDefault();
    const body = text.trim();
    if (!body) return;
    if (!signedIn) {
      onNeedAuth();
      return;
    }
    setSending(true);
    setError(null);
    try {
      await onSubmit(body);
      setText("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  }

  return (
    <form className="comment-form" onSubmit={handleSubmit}>
      <textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder={signedIn ? "Say something about this show..." : "Sign in to join the thread"}
        maxLength={600}
        rows={2}
        onFocus={() => {
          if (!signedIn) onNeedAuth();
        }}
      />
      <div className="comment-form__bar">
        <span className="muted">{text.length}/600</span>
        {error && <span className="error">{error}</span>}
        <button type="submit" className="btn btn--primary btn--small" disabled={sending || !text.trim()}>
          {sending ? "Posting..." : "Post"}
        </button>
      </div>
    </form>
  );
}
