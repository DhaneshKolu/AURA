import { Link } from "react-router-dom";
import { useState } from "react";
import { motion, useScroll, useReducedMotion } from "framer-motion";
import {
  Orbit,
  ArrowRight,
  ArrowUpRight,
  Brain,
  Files,
  BookOpen,
  ArrowDown,
} from "lucide-react";
import OrbitArt from "../components/ui/OrbitArt";
import Practice from "../components/ui/Practice";
import { useAuth } from "../context/AuthContext";

const tour = [
  [
    Files,
    "Documents",
    "Follow the evidence.",
    "Open a source to see the passage behind an answer. Try it with these sample design notes.",
  ],
  [
    Brain,
    "Memory",
    "Decide what stays.",
    "Archive a detail to keep it out of future answers. Restore it any time. Try the switch in this example.",
  ],
  [
    BookOpen,
    "Practice",
    "Take a study break.",
    "Turn your notes into a quiz. Try one question here and get feedback as soon as you choose.",
  ],
];
const sample = [
  {
    question: "Which protocol maps an IPv4 address to a local MAC address?",
    options: ["DNS", "DHCP", "ARP", "HTTP"],
    correct_answer: "ARP",
    explanation:
      "ARP asks devices on the local network for the matching hardware address.",
  },
];
export default function Landing() {
  const { user } = useAuth();
  const { scrollYProgress } = useScroll();
  const reduced =
    useReducedMotion() ||
    localStorage.getItem("aura_motion_enabled") === "false";
  const [archive, setArchive] = useState(false);
  const destination = user ? "/app" : "/register";
  return (
    <div className="intro">
      <div>
        <motion.div className="reading" style={{ scaleX: scrollYProgress }} />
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
          <Link className="start" to={destination}>
            {user ? "Go to workspace" : "Get started"} <ArrowRight size={17} />
          </Link>
        </section>
        <nav className="chapters" aria-label="Interactive tour">
          <a href="#Documents">
            <ArrowDown size={17} />
            Explore AURA
          </a>
          {tour.map(([, label], i) => (
            <a key={label} href={"#" + label}>
              0{i + 1} · {label}
            </a>
          ))}
        </nav>
        {tour.map(([Icon, label, title, caption], i) => (
          <motion.div
            id={label}
            className="chapter"
            key={label}
            initial={reduced ? false : { opacity: 0.35, y: 40 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ amount: 0.18, once: true }}
            transition={{ duration: reduced ? 0 : 0.58 }}
          >
            <div>
              <small>
                <Icon size={20} />0{i + 1} / {label}
              </small>
              <h2>{title}</h2>
              <p>{caption}</p>
            </div>
            <article>
              {i === 0 && (
                <>
                  <strong>Which data store handles search?</strong>
                  <p>The design notes use Qdrant for vector search.</p>
                  <details>
                    <summary>View source · design-notes.pdf</summary>
                    <blockquote>
                      Store original records in PostgreSQL. Index their
                      embeddings in Qdrant for vector search.
                    </blockquote>
                  </details>
                </>
              )}
              {i === 1 && (
                <>
                  <strong>What am I learning?</strong>
                  <p aria-live="polite">
                    {archive
                      ? "No active learning memories."
                      : "You’re learning Redis for distributed caching."}
                  </p>
                  <button onClick={() => setArchive(!archive)}>
                    {archive
                      ? "Restore example memory"
                      : "Archive example memory"}
                  </button>
                </>
              )}
              {i === 2 && <Practice questions={sample} />}
            </article>
          </motion.div>
        ))}
        <footer>
          <Link className="start" to={destination}>
            {user ? "Open AURA" : "Create your workspace"}{" "}
            <ArrowRight size={17} />
          </Link>
        </footer>
      </div>
    </div>
  );
}
