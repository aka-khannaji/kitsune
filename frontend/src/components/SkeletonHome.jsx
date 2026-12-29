// src/components/SkeletonHome.jsx
//
// React concepts: a plain presentational component (props only, no state).
// It renders while useHome() is still waiting for the first response, so the
// page keeps its shape instead of flashing a blank screen.
export function SkeletonHome() {
  return (
    <main className="home skeleton" aria-busy="true" aria-label="Loading the catalogue">
      <p className="sk-note">Waking the catalogue up - the first visit after a quiet spell takes a few seconds.</p>

      <div className="sk-hero">
        <div className="sk-line sk-line--pill" />
        <div className="sk-line sk-line--title" />
        <div className="sk-line sk-line--meta" />
        <div className="sk-line sk-line--text" />
        <div className="sk-line sk-line--text sk-line--short" />
        <div className="sk-actions">
          <div className="sk-block sk-block--btn" />
          <div className="sk-block sk-block--btn" />
        </div>
      </div>

      <div className="sk-chips">
        {Array.from({ length: 7 }).map((_, index) => (
          <div className="sk-block sk-block--chip" key={index} />
        ))}
      </div>

      {[0, 1].map((row) => (
        <section className="row" key={row}>
          <div className="row__head">
            <div className="sk-line sk-line--heading" />
          </div>
          <div className="row__track">
            {Array.from({ length: 8 }).map((_, index) => (
              <div className="sk-card" key={index} />
            ))}
          </div>
        </section>
      ))}
    </main>
  );
}
