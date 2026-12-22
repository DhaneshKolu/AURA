import { useRef, useState } from "react";

// Keep focus and the next action visible without scrolling the page behind the desk.
function focusStep(ref, showActions) {
  requestAnimationFrame(() => {
    const element = ref.current;
    if (!element) return;
    element.focus({ preventScroll: true });
    const stream = element.closest(".stream");
    if (!stream) return;
    const quiz = element.closest(".practice").getBoundingClientRect();
    const view = stream.getBoundingClientRect();
    stream.scrollTop += showActions
      ? Math.max(0, quiz.bottom - view.bottom + 12)
      : Math.min(0, quiz.top - view.top - 12);
  });
}

export default function Practice({ questions }) {
  const [round, setRound] = useState(() => questions.map((_, i) => i));
  const [index, setIndex] = useState(0);
  const [missed, setMissed] = useState([]);
  const [chosen, setChosen] = useState(null);
  const [draft, setDraft] = useState("");
  const heading = useRef(null);
  const feedback = useRef(null);
  const item = questions[round[index]];
  const typed = item.options.length === 0;
  const answered = chosen !== null;
  const finished = answered && index === round.length - 1;
  const completed = index + Number(answered);
  const correct = (value) =>
    typed
      ? value.trim().toLowerCase() === item.correct_answer.toLowerCase()
      : value === item.correct_answer;

  function check(value) {
    if (answered) return;
    setChosen(value);
    if (!correct(value)) setMissed([...missed, round[index]]);
    focusStep(feedback, true);
  }

  function advance(nextRound) {
    if (nextRound) {
      setRound(nextRound);
      setMissed([]);
      setIndex(0);
    } else {
      setIndex(index + 1);
    }
    setChosen(null);
    setDraft("");
    focusStep(heading, false);
  }

  return (
    <div className="practice">
      <div className="progressText">
        <span>
          {round.length === questions.length
            ? `Question ${index + 1} / ${round.length}`
            : `Review ${index + 1} / ${round.length} · Question ${round[index] + 1}`}
        </span>
        <span>{completed - missed.length} correct</span>
      </div>
      <progress
        aria-label="Quiz progress"
        max={round.length}
        value={completed}
      />
      <h3 ref={heading} tabIndex={-1}>
        {item.question}
      </h3>
      {typed ? (
        <form
          className="practiceEntry"
          onSubmit={(event) => {
            event.preventDefault();
            if (draft.trim()) check(draft);
          }}
        >
          <input
            aria-label="Missing word"
            placeholder="Type the missing word"
            autoComplete="off"
            spellCheck={false}
            disabled={answered}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
          />
          {!answered && (
            <>
              <button className="advance" disabled={!draft.trim()}>
                Check
              </button>
              <button type="button" onClick={() => check("")}>
                Reveal
              </button>
            </>
          )}
        </form>
      ) : (
        item.options.map((option, i) => (
          <button
            key={i}
            disabled={answered}
            data-result={
              answered
                ? option === item.correct_answer
                  ? "right"
                  : option === chosen
                    ? "wrong"
                    : ""
                : ""
            }
            onClick={() => check(option)}
          >
            <span>{"ABCD"[i]}</span>
            {option}
          </button>
        ))
      )}
      {answered && (
        <>
          <p ref={feedback} tabIndex={-1}>
            <b>
              {correct(chosen) ? "Correct!" : "Answer: " + item.correct_answer}
            </b>{" "}
            {item.explanation}
          </p>
          {finished ? (
            <>
              <p className="practiceScore" role="status">
                {completed - missed.length} of {round.length} correct
              </p>
              <div className="practiceActions">
                {missed.length > 0 && (
                  <button className="advance" onClick={() => advance(missed)}>
                    Retry missed ({missed.length})
                  </button>
                )}
                <button
                  className={missed.length ? "" : "advance"}
                  onClick={() => advance(questions.map((_, i) => i))}
                >
                  Restart quiz
                </button>
              </div>
            </>
          ) : (
            <button className="advance" onClick={() => advance()}>
              Next question →
            </button>
          )}
        </>
      )}
    </div>
  );
}
