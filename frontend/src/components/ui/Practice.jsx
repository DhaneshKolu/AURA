import api from "../../api/client";
import { useRef, useState } from "react";

function normalizeAnswer(value) {
  return value
    .trim()
    .toLowerCase()
    .replaceAll("’", "'")
    .replaceAll("−", "-")
    .replace(/\s+/g, " ")
    .replace(/\s*([-+*/()])\s*/g, "$1");
}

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

export default function Practice({ questions, messageId, attempt, onReview }) {
  const [round, setRound] = useState(
    () => attempt?.round ?? questions.map((_, i) => i),
  );
  const answers = attempt?.answers ?? [];
  const [index, setIndex] = useState(
    Math.min(answers.length, round.length - 1),
  );
  const version = useRef(attempt?.version ?? 0);
  const [saving, busy] = useState(false),
    [error, fail] = useState("");
  async function persist(action, fields = {}) {
    if (!messageId) return true;
    busy(true);
    fail("");
    try {
      const { data } = await api.put(
        "/goals/practice/" + messageId,
        { version: version.current, action, ...fields },
        { timeout: 12000 },
      );
      version.current = data.version;
      return true;
    } catch (e) {
      const detail = e.response?.data?.detail;
      fail(
        typeof detail === "string"
          ? detail
          : "Your answer couldn’t be saved. Check your connection and retry.",
      );
      return false;
    } finally {
      busy(false);
    }
  }
  const [missed, setMissed] = useState(() =>
    answers.filter((a) => !a.correct).map((a) => a.index),
  );
  const [chosen, setChosen] = useState(answers[index]?.choice ?? null);
  const [draft, setDraft] = useState(answers[index]?.choice ?? "");
  const heading = useRef(null);
  const feedback = useRef(null);
  const item = questions[round[index]];
  const typed = item.options.length === 0;
  const answered = chosen !== null;
  const finished = answered && index === round.length - 1;
  const completed = index + Number(answered);
  const correct = (value) =>
    typed
      ? normalizeAnswer(value) === normalizeAnswer(item.correct_answer)
      : value === item.correct_answer;

  async function check(value) {
    if (
      answered ||
      saving ||
      !(await persist("answer", { index: round[index], choice: value }))
    )
      return;
    setChosen(value);
    if (!correct(value)) setMissed([...missed, round[index]]);
    focusStep(feedback, true);
  }

  async function advance(nextRound, action) {
    if (saving || (nextRound && !(await persist(action)))) return;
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
      {error && <p role="alert">{error}</p>}
      <div className="progressText">
        <span>
          {round.length === questions.length
            ? `Question ${index + 1} / ${round.length}`
            : `Review ${index + 1} / ${round.length} · Question ${round[index] + 1}`}
        </span>
        <span>
          {saving
            ? "Saving…"
            : "Score · " + (completed - missed.length) + " correct"}
        </span>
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
            aria-label={
              item.question.includes("____") ? "Missing word" : "Your answer"
            }
            maxLength={1000}
            placeholder={
              item.question.includes("____")
                ? "Type the missing word"
                : "Type your answer"
            }
            autoComplete="off"
            spellCheck={false}
            disabled={answered || saving}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
          />
          {!answered && (
            <>
              <button className="advance" disabled={saving || !draft.trim()}>
                Check
              </button>
              <button type="button" disabled={saving} onClick={() => check("")}>
                Reveal
              </button>
            </>
          )}
        </form>
      ) : (
        item.options.map((option, i) => (
          <button
            key={i}
            disabled={answered || saving}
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
                {missed.length > 0 && onReview && (
                  <button
                    disabled={saving}
                    onClick={() =>
                      onReview(
                        "Create a study plan from my missed quiz questions",
                        true,
                      )
                    }
                  >
                    Plan a review
                  </button>
                )}
                {missed.length > 0 && (
                  <button
                    disabled={saving}
                    className="advance"
                    onClick={() => advance(missed, "retry")}
                  >
                    Retry missed ({missed.length})
                  </button>
                )}
                <button
                  disabled={saving}
                  className={missed.length ? "" : "advance"}
                  onClick={() =>
                    advance(
                      questions.map((_, i) => i),
                      "restart",
                    )
                  }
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
