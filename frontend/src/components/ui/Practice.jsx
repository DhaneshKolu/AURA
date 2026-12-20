import { useState } from "react";
export default function Practice({ questions }) {
  const [index, setIndex] = useState(0),
    [chosen, setChosen] = useState(null),
    [score, setScore] = useState(0);
  const item = questions[index],
    answered = chosen !== null;
  return (
    <div className="practice">
      <div className="progressText">
        <span>
          Question {index + 1} / {questions.length}
        </span>
        <span>{score} correct</span>
      </div>
      <progress max={questions.length} value={index + Number(answered)} />
      <h3>{item.question}</h3>
      {item.options.map((option, i) => (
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
          onClick={() => {
            setChosen(option);
            if (option === item.correct_answer) setScore(score + 1);
          }}
        >
          <span>{"ABCD"[i]}</span>
          {option}
        </button>
      ))}
      <div role="status">
        {answered && (
          <p>
            <b>
              {chosen === item.correct_answer
                ? "Correct!"
                : "Answer: " + item.correct_answer}
            </b>{" "}
            {item.explanation}
          </p>
        )}
      </div>
      {answered && (
        <button
          className="advance"
          onClick={() => {
            setChosen(null);
            if (index === questions.length - 1) {
              setIndex(0);
              setScore(0);
            } else setIndex(index + 1);
          }}
        >
          {index === questions.length - 1 ? "Try again" : "Next question →"}
        </button>
      )}
    </div>
  );
}
