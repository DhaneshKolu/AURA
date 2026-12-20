import { Link } from "react-router-dom";
import { useState } from "react";
import {
  Orbit,
  ArrowRight,
  ArrowUpRight,
  Brain,
  Files,
  BookOpen,
} from "lucide-react";
import OrbitArt from "../components/ui/OrbitArt";
import { useAuth } from "../context/AuthContext";
const examples = [
  [
    Files,
    "Documents",
    "Which data store handles search?",
    "The design notes use Qdrant for vector search.",
    "Source · design-notes.pdf",
  ],
  [
    Brain,
    "Memory",
    "What am I learning?",
    "You’re learning Redis for distributed caching.",
    "Personal memory · Skills",
  ],
  [
    BookOpen,
    "Study",
    "Quiz me on my networks notes.",
    "Which protocol resolves an IPv4 address to a local MAC address?",
    "Reveal answer · ARP",
  ],
];
export default function Landing() {
  const [index, setIndex] = useState(0);
  const { user } = useAuth();
  const [, , question, answer, source] = examples[index];
  return (
    <div className="intro">
      <div>
        <header>
          <span className="a-brand">
            <Orbit />
            AURA
          </span>
          <Link to={user ? "/app" : "/login"}>
            {user ? "Open workspace" : "Sign in"}{" "}
            <ArrowUpRight className="inline" size={16} />
          </Link>
        </header>
        <section>
          <OrbitArt />
          <h1>
            Your knowledge,
            <br />
            <em>in conversation.</em>
          </h1>
          <p>
            Ask questions across your files, keep track of personal goals and
            turn notes into quizzes.
          </p>
          <Link className="start" to={user ? "/app" : "/register"}>
            {user ? "Go to workspace" : "Get started"} <ArrowRight size={17} />
          </Link>
        </section>
        <div className="demo">
          <div>
            <strong>Explore an example</strong>
            <div className="suggest">
              {examples.map(([Icon, title], i) => (
                <button
                  aria-pressed={index === i}
                  key={title}
                  onClick={() => setIndex(i)}
                >
                  <Icon size={15} />
                  {title}
                </button>
              ))}
            </div>
          </div>
          <article key={index}>
            <strong>{question}</strong>
            <p>{answer}</p>
            {index === 2 ? (
              <details>
                <summary>Reveal answer</summary>ARP · Address Resolution
                Protocol
              </details>
            ) : (
              <small>{source}</small>
            )}
          </article>
        </div>
      </div>
    </div>
  );
}
