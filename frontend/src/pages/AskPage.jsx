// src/pages/AskPage.jsx
//
// React concepts:
//   useSearchParams -> read ?q= so a shared link answers the same question
//   useEffect       -> run the question once when the page opens with ?q=
//   custom hook     -> useAskKitsune() holds loading / answer / error
//   conditional rendering -> skeleton while loading, notice when the AI is out,
//                            cards when there is an answer
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AskExamples } from "../components/AskExamples";
import { AskPickCard } from "../components/AskPickCard";
import { useAskKitsune } from "../hooks/useAskKitsune";
import { useOnline } from "../hooks/useOnline";

// The model writes its intro as one line per sentence, and the page used to
// render it with white-space: pre-line, so a short paragraph looked like six
// stray lines. Single newlines are joined into a paragraph here; a blank line
// is a real break, and the intro is capped at two blocks.
function proseBlocks(text) {
  if (!text) return [];
  return text
    .split(/\n{2,}/)
    .map((block) => block.replace(/\s*\n\s*/g, " ").trim())
    .filter(Boolean)
    .slice(0, 2);
}

function sourceSites(picks) {
  const sites = new Set();
  for (const pick of picks || []) {
    for (const link of pick.official || []) if (link.site) sites.add(link.site);
  }
  return [...sites].slice(0, 4);
}

export function AskPage() {
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const [text, setText] = useState(query);
  const { answer, streamedIntro, loading, error, ask } = useAskKitsune();
  const online = useOnline();

  // One effect, keyed on the URL question: opening /ask?q=... runs it, and
  // pressing back to a previous question runs that one again.
  useEffect(() => {
    if (query) ask(query);
  }, [query, ask]);

  function submit(event) {
    event.preventDefault();
    const question = text.trim();
    if (!question) return;
    // Put the question in the URL so the answer is shareable and the back
    // button works; the effect above does the fetching.
    setParams({ q: question });
  }

  function pickExample(example) {
    setText(example);
    setParams({ q: example });
  }

  const isFallback = answer && answer.mode !== "model" && answer.mode !== "cache";

  return (
    <main className="ask-page">
      <header className="ask-page__head">
        <p className="ask-page__eyebrow">Ask Kitsune</p>
        <h1>Tell us what you feel like watching</h1>
        <p className="ask-page__sub">
          It searches AniList live, then a language model picks a few titles and says why.
          Every title and score on the card comes from that search, and only official streaming
          services are linked - no mirrors, no torrents.
        </p>
      </header>

      {!online && (
        <p className="ask-page__offline" role="status">
          Ask Kitsune needs a connection: it searches the catalogue live for every question, so there is
          nothing to answer from offline. The rest of the site still works from the cache.
        </p>
      )}

      <form className="ask-page__form" onSubmit={submit}>
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="dark thriller under 25 eps"
          aria-label="What do you want to watch?"
          maxLength={200}
        />
        <button type="submit" className="btn btn--primary" disabled={loading || !online}>
          {loading ? "Thinking…" : "Ask"}
        </button>
      </form>

      <AskExamples onPick={pickExample} />

      {error && <p className="error ask-page__error">{error}</p>}

      {loading && !streamedIntro && (
        <div className="ask-skeleton" aria-live="polite">
          <div className="ask-skeleton__line" />
          {[0, 1, 2].map((index) => (
            <div key={index} className="ask-skeleton__card" />
          ))}
        </div>
      )}

      {loading && streamedIntro && (
        <section className="ask-answer ask-answer--live" aria-live="polite">
          <p className="ask-answer__intro">
            {String(streamedIntro).replace(/\s*\n\s*/g, " ")}
            <span className="ask-caret" aria-hidden="true" />
          </p>
          <div className="ask-skeleton">
            {[0, 1, 2].map((index) => (
              <div key={index} className="ask-skeleton__card" />
            ))}
          </div>
        </section>
      )}

      {!loading && answer && (
        <section className="ask-answer">
          {proseBlocks(answer.intro).map((block, index) => (
            <p className="ask-answer__intro" key={index}>
              {block}
            </p>
          ))}

          {answer.personal_note && <p className="ask-answer__personal-note">{answer.personal_note}</p>}

          {answer.overview && <p className="ask-answer__overview">{answer.overview}</p>}

          {answer.clarify && (
            <div className="ask-clarify">
              <p className="ask-clarify__question">{answer.clarify.question}</p>
              <div className="ask-clarify__options">
                {answer.clarify.options.map((option) => (
                  <button
                    key={option}
                    type="button"
                    className="chip"
                    onClick={() => {
                      const next = `${query || text} ${option}`.trim();
                      setText(next);
                      setParams({ q: next });
                    }}
                  >
                    {option}
                  </button>
                ))}
              </div>
              {answer.clarify.why && <p className="ask-clarify__why">{answer.clarify.why}</p>}
            </div>
          )}

          {isFallback && answer.note && <p className="ask-answer__note">{answer.note}</p>}

          <div className="ask-answer__list">
            {answer.picks.map((pick, index) => (
              <AskPickCard key={pick.id} pick={pick} index={index} />
            ))}
          </div>

          {answer.picks.length > 0 && (
            <p className="ask-answer__sources">
              <span className="ask-answer__sources-label">Sources</span>
              Catalogue, posters and scores from{" "}
              <a href="https://anilist.co" target="_blank" rel="noreferrer">
                AniList
              </a>
              . Streaming availability from JustWatch
              {sourceSites(answer.picks).length > 0
                ? `, checked on ${sourceSites(answer.picks).join(", ")}`
                : ""}
              .{" "}
              {answer.picks.some((pick) => pick.in_catalogue === false)
                ? "Picks we have a page for open here; the rest are marked on AniList."
                : "Every pick opens its own page here."}
            </p>
          )}

          {answer.picks.length === 0 && !answer.refused && (
            <p className="ask-answer__note">
              Nothing in the catalogue matches that yet. Try widening it, or{" "}
              <Link to="/search">browse everything</Link>.
            </p>
          )}
        </section>
      )}

      {!loading && !answer && !error && (
        <p className="ask-page__hint">
          Ask in your own words. Episode counts, decades, moods and "like X but…" all work.
        </p>
      )}


    </main>
  );
}
