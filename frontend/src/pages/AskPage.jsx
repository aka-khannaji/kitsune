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
import { useAuth } from "../hooks/useAuth";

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

// Six anime-shaped suggestions. Three are shown; "More ideas" reveals the rest.
// They are not personalised: the visitors are strangers.
// Order matters: the first three are the ones verified against the live API on
// 29 Dec (model answer, six picks, non-empty reasons, model section headings).
// The fourth is a question whose answer is already cached, so it costs no call.
// The last two are untested - they fell back while the free tier was rate
// limited - and stay behind "More ideas" until they are verified.
const SUGGESTIONS = [
  { icon: "mask", text: "Something like One Piece but shorter" },
  { icon: "clock", text: "A film for tonight, under two hours" },
  { icon: "flame", text: "Anime with a female lead who is not a fighter" },
  { icon: "moon", text: "Something dark and psychological under 25 episodes" },
  { icon: "leaf", text: "A cosy slice of life to relax to" },
  { icon: "globe", text: "Best free to watch anime in India" },
];

// Real glyphs, drawn inline: 24x24 paths, no icon font, no request.
const SUGGESTION_ICONS = {
  mask: <path d="M3.5 5.5h17v5.5a8.5 8.5 0 0 1-17 0zM8 9.5h.01M16 9.5h.01" />,
  clock: <path d="M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4.5l3 1.8" />,
  moon: <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />,
  leaf: <path d="M5 19c0-8 5-13 14-13 0 9-5 13-14 13zM5 19c3-4 6-6.5 10-8" />,
  flame: <path d="M12 3c4 4.5 6 7 6 10a6 6 0 0 1-12 0c0-2 1-3.5 3-5.5 0 2 .5 3 1.5 3.5C11 9 11.5 6.5 12 3z" />,
  globe: <path d="M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM4 12h16M12 4c2.5 2.5 3.5 5 3.5 8s-1 5.5-3.5 8c-2.5-2.5-3.5-5-3.5-8s1-5.5 3.5-8z" />,
};

// The greeting carries the time of day, so a 1am visitor is not told good
// morning. The name comes from the session and is never invented.
function greetingFor(hour, name) {
  const who = name ? `, ${name}` : "";
  if (hour >= 5 && hour < 12) return `Morning${who}. What are you in the mood for?`;
  if (hour >= 12 && hour < 17) return `Afternoon${who}. What's the vibe?`;
  if (hour >= 17 && hour < 22) return `Evening${who}. What are we watching?`;
  return `Still up${who}? What are you in the mood for?`;
}

function firstNameOf(user) {
  const raw = (user?.display_name || user?.displayName || "").trim();
  if (!raw) return "";
  return raw.split(/\s+/)[0];
}

// Section headings: the answer's own sections when the model sends them, and a
// genre-overlap grouping when it does not. No heading for a group of one.
const SECTION_FALLBACK_TITLES = ["The closest matches", "Also worth a look", "Different direction"];

function groupPicks(answer) {
  const picks = answer.picks || [];
  if (Array.isArray(answer.sections) && answer.sections.length > 0) {
    const byId = new Map(picks.map((pick) => [pick.id, pick]));
    const used = new Set();
    const groups = answer.sections
      .map((section) => {
        const items = (section.ids || []).map((id) => byId.get(id)).filter(Boolean);
        items.forEach((item) => used.add(item.id));
        return { title: section.title, picks: items };
      })
      .filter((group) => group.picks.length > 0);
    const rest = picks.filter((pick) => !used.has(pick.id));
    if (rest.length) groups.push({ title: SECTION_FALLBACK_TITLES[2], picks: rest });
    return groups;
  }
  // Fallback: cluster by shared genre, strongest overlap first.
  const remaining = [...picks];
  const groups = [];
  while (remaining.length > 0 && groups.length < 3) {
    const seed = remaining.shift();
    const seedGenres = new Set(seed.genres || []);
    const cluster = [seed];
    for (let i = remaining.length - 1; i >= 0; i -= 1) {
      const genres = remaining[i].genres || [];
      if (genres.some((genre) => seedGenres.has(genre))) cluster.push(remaining.splice(i, 1)[0]);
    }
    const shared = (seed.genres || []).slice(0, 2).join(" & ");
    groups.push({
      title: cluster.length > 1 && shared ? shared : SECTION_FALLBACK_TITLES[groups.length] || "More to try",
      picks: cluster,
    });
  }
  return groups;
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
  const { user } = useAuth();
  const [moreOpen, setMoreOpen] = useState(false);
  const welcome = !query && !loading && !answer && !error;
  const greeting = greetingFor(new Date().getHours(), firstNameOf(user));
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
    <main className={welcome ? "ask-page ask-page--welcome" : "ask-page"}>
      {welcome ? (
        <header className="ask-welcome">
          <span className="ask-welcome__mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <path d="M3 5l9 5 9-5-2 12-7 5-7-5-2-12z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
              <circle cx="9" cy="10.5" r="1.1" fill="currentColor" />
              <circle cx="15" cy="10.5" r="1.1" fill="currentColor" />
            </svg>
          </span>
          <h1 className="ask-welcome__greeting">{greeting}</h1>
          <p className="ask-welcome__positioning">
            Describe a mood, a length, a vibe. Kitsune searches the catalogue live and answers with
            titles, not links to somewhere else.
          </p>
        </header>
      ) : (
        <header className="ask-page__head">
          <p className="ask-page__eyebrow">Ask Kitsune</p>
          <h1>Tell us what you feel like watching</h1>
          <p className="ask-page__sub">
            It reads what you asked for, searches our catalogue, and a language model says why each pick fits.
            Every title, episode count and score comes from the catalogue, and only official
            streaming services are linked - no mirrors, no torrents.
          </p>
        </header>
      )}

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

      {welcome ? (
        <div className="ask-suggest">
          <ul className="ask-suggest__list">
            {SUGGESTIONS.slice(0, 3).map((item, index) => (
              <li key={item.text} style={{ "--enter-delay": `${index * 60}ms` }}>
                <button type="button" className="ask-suggest__row" onClick={() => pickExample(item.text)}>
                  <span className="ask-suggest__icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
                      {SUGGESTION_ICONS[item.icon]}
                    </svg>
                  </span>
                  {item.text}
                </button>
              </li>
            ))}
          </ul>
          <button
            type="button"
            className="ask-suggest__more"
            aria-expanded={moreOpen}
            onClick={() => setMoreOpen((open) => !open)}
          >
            {moreOpen ? "Fewer ideas" : "More ideas"}
          </button>
          {moreOpen && (
            <ul className="ask-suggest__list ask-suggest__list--more">
              {SUGGESTIONS.slice(3).map((item, index) => (
                <li key={item.text} style={{ "--enter-delay": `${index * 60}ms` }}>
                  <button type="button" className="ask-suggest__row" onClick={() => pickExample(item.text)}>
                    <span className="ask-suggest__icon" aria-hidden="true">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
                        {SUGGESTION_ICONS[item.icon]}
                      </svg>
                    </span>
                    {item.text}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <AskExamples onPick={pickExample} />
      )}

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

          {groupPicks(answer).map((group) => (
            <section className="ask-answer__section" key={group.title}>
              <h2 className="ask-answer__section-title">{group.title}</h2>
              <div className="ask-answer__list">
                {group.picks.map((pick, index) => (
                  <AskPickCard key={pick.id} pick={pick} index={index} />
                ))}
              </div>
            </section>
          ))}

          {answer.picks.length > 0 && (
            <p className="ask-answer__sources">
              <span className="ask-answer__sources-label">Sources</span>
              Catalogue, posters and scores from{" "}
              <a href="https://anilist.co" target="_blank" rel="noreferrer">
                Catalogue
              </a>
              . Streaming availability from JustWatch
              {sourceSites(answer.picks).length > 0
                ? `, checked on ${sourceSites(answer.picks).join(", ")}`
                : ""}
              .{" "}
              {answer.picks.some((pick) => pick.in_catalogue === false)
                ? "Every pick opens its own page here."
                : "Every pick opens its own page here."}
            </p>
          )}

          {answer.picks.length === 0 && !answer.refused && !answer.clarify && (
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
