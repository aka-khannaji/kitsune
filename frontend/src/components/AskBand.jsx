// src/components/AskBand.jsx
//
// The entry point on the home page: one line, one box, one button. It does not
// call the API itself - it sends the question to /ask, where the full answer
// page lives. That keeps the home page fast.
import { useState } from "react";
import { useNavigate } from "react-router-dom";

export function AskBand() {
  const [text, setText] = useState("");
  const navigate = useNavigate();

  function submit(event) {
    event.preventDefault();
    const question = text.trim();
    navigate(question ? `/ask?q=${encodeURIComponent(question)}` : "/ask");
  }

  return (
    <section className="ask-band">
      <div className="ask-band__text">
        <p className="ask-band__eyebrow">Ask Kitsune</p>
        <h2>Not sure what to watch? Describe it.</h2>
        <p className="ask-band__sub">
          Plain words in, real titles out. It reads our catalogue first, then explains each pick.
        </p>
      </div>
      <form className="ask-band__form" onSubmit={submit}>
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="e.g. dark thriller under 25 episodes"
          aria-label="Ask Kitsune what to watch"
        />
        <button type="submit" className="btn btn--primary">
          Ask
        </button>
      </form>
    </section>
  );
}
