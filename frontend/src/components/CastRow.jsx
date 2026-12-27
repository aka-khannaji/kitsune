// src/components/CastRow.jsx
//
// React concepts: props + .map. Small enough to read in one screen.
export function CastRow({ characters }) {
  if (!characters || characters.length === 0) return null;

  return (
    <section className="cast">
      <h2>Characters &amp; voice cast</h2>
      <div className="cast__track">
        {characters.map((character) => (
          <figure className="cast__item" key={character.name}>
            <div className="cast__image">
              {character.image ? <img src={character.image} alt="" loading="lazy" /> : <span>{character.name[0]}</span>}
            </div>
            <figcaption>
              <strong>{character.name}</strong>
              <small>{character.voice_actor ? `CV: ${character.voice_actor}` : character.role}</small>
            </figcaption>
          </figure>
        ))}
      </div>
    </section>
  );
}
