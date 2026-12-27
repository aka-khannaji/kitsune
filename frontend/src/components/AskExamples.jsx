// src/components/AskExamples.jsx
//
// React concept: props. The page owns the list of examples and the click
// handler; this component only draws the buttons.
const EXAMPLES = [
  "Something dark and psychological under 25 episodes",
  "Like One Piece but shorter",
  "A cosy slice of life to relax to",
  "Best free to watch anime in India",
  "A 2020s romance that is not a harem",
];

export function AskExamples({ onPick }) {
  return (
    <div className="ask-examples">
      <p className="ask-examples__label">Try one of these</p>
      <div className="ask-examples__row">
        {EXAMPLES.map((example) => (
          <button key={example} type="button" className="chip" onClick={() => onPick(example)}>
            {example}
          </button>
        ))}
      </div>
    </div>
  );
}
