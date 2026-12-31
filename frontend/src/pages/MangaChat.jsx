// src/pages/MangaChat.jsx
//
// Ask Kitsune, drawn as a manga page rather than a chat window.
//
// Why panels and not bubbles: the reference site this rebuild follows has no
// chat at all, so this page is ours. Bubbles would make it look like every
// other assistant; panels are the one visual language anime viewers already
// read a conversation in.
//
// What it is not: it is not a new AI. It calls the same grounded endpoint as
// before (useAskKitsune -> /api/assistant/stream), which reads the catalogue
// first and never invents a title. The picks below are the API's own picks,
// with the API's own reasons.
//
// React concepts:
//   useState/useRef -> the question, the panel history, and the typing timer
//   useEffect       -> run a shared ?q= once, and clear the timer on unmount
//   useSearchParams -> a link to /ask?q=... answers that question on open
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAskKitsune } from "../hooks/useAskKitsune";

const SUGGESTIONS = [
  "Something like One Piece but shorter",
  "A film for tonight, under two hours",
  "Anime with a female lead who is not a fighter",
];

// The face in the corner. Three states, three drawings - no image files, so it
// costs nothing to load and cannot go missing.
function Sensei({ state }) {
  const eye = state === "nothing" ? 2.6 : 3.2;
  return (
    <span className={`sensei sensei--${state}`} aria-hidden="true">
      <svg viewBox="0 0 40 40">
        <circle cx="20" cy="20" r="18" className="sensei__face" />
        {state === "thinking" ? (
          <>
            <path d="M12 18h6M22 18h6" className="sensei__line" />
            <circle cx="27" cy="27" r="1.6" className="sensei__dot" />
          </>
        ) : state === "nothing" ? (
          <>
            <path d="M12 18l5 5M17 18l-5 5M23 18l5 5M28 18l-5 5" className="sensei__line" />
            <path d="M15 28q5 -3 10 0" className="sensei__line" />
          </>
        ) : (
          <>
            <circle cx="14.5" cy="17.5" r={eye} className="sensei__eye" />
            <circle cx="25.5" cy="17.5" r={eye} className="sensei__eye" />
            <path d="M15 26q5 4 10 0" className="sensei__line" />
          </>
        )}
      </svg>
    </span>
  );
}

// The intro is typed out the way a subtitle lands: a few characters at a time,
// then the whole line. It never delays the answer - the picks are already in the
// document and only the text waits - and reduced-motion skips it entirely.
function useTyped(text) {
  const [shown, setShown] = useState("");
  useEffect(() => {
    if (!text) {
      setShown("");
      return;
    }
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduce) {
      setShown(text);
      return;
    }
    let index = 0;
    setShown("");
    const timer = window.setInterval(() => {
      index = Math.min(text.length, index + 3);
      setShown(text.slice(0, index));
      if (index >= text.length) window.clearInterval(timer);
    }, 16);
    return () => window.clearInterval(timer);
  }, [text]);
  return shown;
}

// A pick, drawn as a next-episode preview: the little card that runs after an
// episode, with the still, the title, the facts and one line of why.
function PreviewCard({ pick, index }) {
  return (
    <Link to={`/title/${pick.slug}`} className="preview-card">
      <span className="preview-card__label">Next up · {index + 1}</span>
      <span className="preview-card__still">
        {pick.poster ? <img src={pick.poster} alt="" loading="lazy" /> : null}
        <span className="preview-card__scrim" aria-hidden="true" />
        <span className="preview-card__title">{pick.title}</span>
      </span>
      <span className="preview-card__facts">
        {[pick.year, pick.episodes ? `${pick.episodes} ep` : pick.format, pick.score ? pick.score.toFixed(1) : null]
          .filter(Boolean)
          .join(" · ")}
      </span>
      {pick.reason ? <span className="preview-card__reason">{pick.reason}</span> : null}
    </Link>
  );
}

export function MangaChat() {
  const [params, setParams] = useSearchParams();
  const { answer, streamedIntro, loading, error, ask } = useAskKitsune();
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const started = useRef(false);

  const initial = params.get("q") || "";
  useEffect(() => {
    if (initial && !started.current) {
      started.current = true;
      setAsked(initial);
      ask(initial);
    }
  }, [initial, ask]);

  function submit(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text) return;
    setAsked(text);
    setQuestion("");
    setParams({ q: text }, { replace: true });
    ask(text);
  }

  function pickSuggestion(text) {
    setAsked(text);
    setParams({ q: text }, { replace: true });
    ask(text);
  }

  const intro = streamedIntro || answer?.intro || "";
  const typed = useTyped(answer && !loading ? intro : "");
  const picks = answer?.picks || [];
  const nothing = Boolean(answer) && picks.length === 0 && !loading;
  const state = loading ? "thinking" : nothing ? "nothing" : answer ? "found" : "idle";

  return (
    <main className="manga">
      <header className="manga__head">
        <p className="manga__kicker">Ask Kitsune</p>
        <h1>Tell me the mood. I&rsquo;ll find the episode.</h1>
        <p className="manga__sub">
          It reads this catalogue first and answers from it. If nothing fits, it says so.
        </p>
      </header>

      {!asked && !loading && (
        <section className="manga__empty">
          <div className="panel panel--prompt">
            <Sensei state="idle" />
            <p>What are you in the mood for? A length, a feeling, a thing you liked.</p>
          </div>
          <div className="manga__suggestions">
            {SUGGESTIONS.map((text) => (
              <button key={text} type="button" className="panel panel--suggest" onClick={() => pickSuggestion(text)}>
                {text}
              </button>
            ))}
          </div>
        </section>
      )}

      {asked && (
        <section className="manga__turn">
          <div className="panel panel--you">
            <span className="panel__who">You</span>
            <p>{asked}</p>
          </div>

          {loading && (
            <div className="panel panel--answer panel--thinking">
              <Sensei state="thinking" />
              <p className="manga__typing">
                Reading the catalogue<span className="manga__ellipsis" />
              </p>
            </div>
          )}

          {error && !loading && (
            <div className="panel panel--answer panel--error">
              <Sensei state="nothing" />
              <p>{error}</p>
            </div>
          )}

          {answer && !loading && (
            <div className={`panel panel--answer${nothing ? " panel--nothing" : ""}`}>
              <Sensei state={state} />
              <div className="manga__answer-body">
                {nothing ? (
                  <>
                    <p className="manga__subtitle">
                      Nothing in the catalogue matches that one. {answer.understood ? `I read it as: ${answer.understood}.` : ""}
                    </p>
                    <p className="manga__note">
                      {answer.note || "Try a mood, a length, or a title you already like."}
                    </p>
                  </>
                ) : (
                  <>
                    <p className="manga__subtitle">{typed || intro}</p>
                    {answer.overview ? <p className="manga__note">{answer.overview}</p> : null}
                    <div className="manga__picks">
                      {picks.slice(0, 4).map((pick, index) => (
                        <PreviewCard key={pick.id ?? pick.slug ?? index} pick={pick} index={index} />
                      ))}
                    </div>
                    {answer.note ? <p className="manga__note">{answer.note}</p> : null}
                  </>
                )}
              </div>
            </div>
          )}
        </section>
      )}

      <form className="manga__composer" onSubmit={submit}>
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Dark thriller under 25 episodes"
          aria-label="Ask Kitsune what to watch"
        />
        <button type="submit" className="btn btn--primary" disabled={loading}>
          {loading ? "Thinking" : "Ask"}
        </button>
      </form>
    </main>
  );
}
