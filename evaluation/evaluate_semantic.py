"""Measure automatic intent acceptance and passage ranking on small synthetic inputs.

Run with the application's real encoder. No account, database queries or writes.
Use --ollama to score the constrained model on the non-accepted cases separately.
"""

import argparse
import statistics
from math import sumprod
from time import perf_counter

from app.agent.semantic import SemanticPlanner
from app.services.embedding_service import EmbeddingService
from app.services.passage_ranking import candidate_limit, rerank
from app.services.retrieval_service import RetrievalService
from evaluation.semantic_validation import VALIDATION, CONTRASTS

# Development cases for calibrating the descriptions. The two previous subjects
# for every case are TCP then UDP. Never include evaluation phrases in the index.
CASES = {
    "overview": [
        "What is the central message of the reading?",
        "Could you condense this handout into its most valuable points?",
        "What are the big themes across these pages?",
        "If I only skim the paper, what should I remember?",
    ],
    "lesson": [
        "Please guide a complete beginner through all of this.",
        "Break down the logic using a worked illustration.",
        "The explanation was too advanced for me, could we go step by step?",
        "I'm having trouble following the reasoning. Start with the basics.",
    ],
    "compare": [
        "Contrast their strengths and weaknesses.",
        "Where do the previous two ideas diverge?",
        "Would you pick the former or the latter for a call?",
        "How do the two approaches differ in practice?",
    ],
    "quiz": [
        "Can you assess my knowledge with a few questions?",
        "Could we do a short practice exam?",
        "I want to try answering some questions on these notes.",
        "Let's see if I can pass a test on the chapter.",
    ],
    "flashcards": [
        "Split this chapter into a set of recall cards.",
        "Put each concept on the front of a card and the definition on the reverse.",
        "Can I get a deck for spaced repetition?",
        "Prepare revision cards I can flip over to check my answers.",
    ],
    "follow": [
        "What would happen if it failed?",
        "Why would anyone use it in real life?",
        "What effect would that have on the receiver?",
        "Does the same apply if packets arrive late?",
    ],
    "question": [
        "How are eigenvalues related to the determinant?",
        "How do you calculate the mean of a distribution?",
        "What is the job of a network switch?",
        "Why does a binary search require sorted input?",
        "What is the purpose of a practice test?",
        "Why are revision cards effective for language learning?",
        "What is the difference between a mutex and a semaphore?",
        "Explain the tradeoffs between BFS and DFS.",
    ],
}

# Additional challenge cases used to set the stricter whole-file threshold.
CHALLENGE = {
    "overview": [
        "Could I get the highlights of the assigned chapter?",
        "In broad terms what is the writer getting at?",
        "Make a short outline of the important points in here.",
    ],
    "lesson": [
        "That was a bit too technical. Can we take it slower?",
        "I'm starting from zero, teach this to me in simple terms.",
        "I didn't follow that last part, illustrate the idea for me.",
    ],
    "follow": [
        "Would that stop the receiver getting the message?",
        "Where would someone actually put this to use?",
        "Could it still work if the network was congested?",
    ],
    "compare": [
        "When would I use the first instead of the second?",
        "Help me distinguish the pair we covered.",
        "Does either one have an advantage over the other?",
    ],
    "quiz": [
        "See whether I can answer some exam-style questions.",
        "Let's do a knowledge check on this chapter.",
        "Could you test me on the material we have covered?",
    ],
    "flashcards": [
        "Give me a pack of cards for self study.",
        "I'd like one study card per key point with the solution on the back.",
        "Can you make an Anki deck out of the text?",
    ],
    "question": [
        "Why does a router keep a forwarding table?",
        "Under what condition does gradient descent converge?",
        "Explain why deadlocks arise.",
        "How do you measure the difficulty of an exam?",
        "Can using flashcards help with long term recall?",
        "What's the difference between a compiler and an interpreter?",
    ],
}

# Held out from description/threshold tuning. Keep misses visible.
HOLDOUT = {
    "overview": [
        "I haven't read it yet. What's worth knowing?",
        "What do these pages mainly deal with?",
        "Pull out the main ideas for me in a few lines.",
        "Give me the gist of the entire reading.",
    ],
    "lesson": [
        "I still find this confusing. Can you teach me with examples?",
        "Walk me through the intuition behind the last explanation.",
        "Pretend I'm new to this subject and explain the basics.",
        "That went by too quickly for me to understand.",
    ],
    "compare": [
        "What are the pros and cons of each of them?",
        "Of the two which would you recommend and for what reason?",
        "How does that compare to the one before?",
        "In what ways are the two similar?",
    ],
    "quiz": [
        "Give me a few problems to check my grasp of this.",
        "Can I have a mini test based on what I read?",
        "I need some questions to practise before tomorrow.",
        "Can we revise by you asking and me answering?",
    ],
    "flashcards": [
        "Make me a deck so I can revise on the bus.",
        "Organise those facts as cards for revision.",
        "Could you format the chapter as front and back prompts?",
        "I want a card for each term and its meaning.",
    ],
    "follow": [
        "And why would that matter for a video stream?",
        "What do we gain by using it?",
        "If that were removed would it still function?",
        "Can that also happen in a wired network?",
    ],
    "question": [
        "What is an acknowledgement packet?",
        "Why do we use checksums in networking?",
        "Explain how a database index speeds up a lookup.",
        "How does breadth first search differ from depth first search?",
        "Are multiple choice exams good measures of understanding?",
        "How does spaced repetition affect forgetting?",
        "Does a regular language remain regular under reversal?",
        "What is a mock object used for in unit testing?",
    ],
}

PASSAGES = [
    "A matrix determinant is the product of its eigenvalues.",
    "A binary heap supports insertion in logarithmic time.",
    "TCP numbers its data and retransmits lost packets for reliable delivery.",
    "UDP is a connectionless protocol with no delivery guarantees.",
    "Database normalization decomposes relations to reduce redundant data.",
    "Gradient descent moves parameters opposite the gradient to minimize the loss.",
]
RANKING = [
    ("Which protocol recovers missing packets?", 2),
    ("Which transport does not guarantee receipt?", 3),
    ("How do we reduce duplication in database tables?", 4),
    ("What is the complexity of adding an element to a heap?", 1),
    ("How are eigenvalues connected to a determinant?", 0),
    ("Which optimization step reduces loss by adjusting weights?", 5),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ollama",
        action="store_true",
        help="also classify abstentions using the configured Ollama",
    )
    args = parser.parse_args()
    planner = SemanticPlanner()
    start = perf_counter()
    planner.decide("Warm up the encoder")
    print(
        "Encoder and classifier startup ms", round((perf_counter() - start) * 1000, 1)
    )
    for name, cases in (
        ("Development", CASES),
        ("Challenge", CHALLENGE),
        ("Held out", HOLDOUT),
        ("New validation", VALIDATION),
    ):
        print(name)
        evaluate(planner, cases, args.ollama)
    ranking("Original", PASSAGES, RANKING)
    ranking(
        "Contrasts",
        [text for _, a, b in CONTRASTS for text in (a, b)],
        [(query, 2 * i) for i, (query, _, _) in enumerate(CONTRASTS)],
    )


def evaluate(planner, cases, ollama):
    elapsed = []
    accepted = correct = resolved = attempted = 0
    for expected, questions in cases.items():
        for question in questions:
            start = perf_counter()
            decision = planner.decide(question)
            elapsed.append((perf_counter() - start) * 1000)
            if decision.confident:
                accepted += 1
                correct += decision.intent == expected
                if decision.intent != expected:
                    print(
                        "Wrong:",
                        question,
                        "expected",
                        expected,
                        "accepted",
                        decision.intent,
                    )
            else:
                print(
                    "Abstained:",
                    question,
                    "nearest",
                    decision.intent,
                    "score/margin",
                    round(decision.score, 2),
                    round(decision.margin, 2),
                )
                if ollama:
                    attempted += 1
                    try:
                        intent, _ = planner.resolve(
                            question, ["What is TCP?", "What is UDP?"]
                        )
                    except (RuntimeError, OSError, ValueError):
                        intent = "unavailable"
                    resolved += intent == expected
                    if intent != expected:
                        print(
                            "Resolver:",
                            question,
                            "expected",
                            expected,
                            "received",
                            intent,
                        )
    print(
        f"Encoder accepted {accepted}/{len(elapsed)}, correct {correct}/{accepted} accepted, abstained {len(elapsed) - accepted}."
    )
    print("Warm decision median ms", round(statistics.median(elapsed), 2))
    if attempted:
        print(f"Resolver correct {resolved}/{attempted} abstentions.")


def ranking(name, passages, queries):
    encoder = EmbeddingService()
    vectors = encoder.embed_texts(passages)
    dense = hybrid = 0
    for query, target in queries:
        vector = encoder.embed_text(query)
        rows = [
            {"id": i, "score": sumprod(vector, embedding), "content": passages[i]}
            for i, embedding in enumerate(vectors)
        ]
        rows.sort(key=lambda row: row["score"], reverse=True)
        pool = [
            row
            for row in rows[: candidate_limit(1)]
            if row["score"] >= RetrievalService.MIN_RELEVANCE_SCORE
        ]
        dense += bool(pool and pool[0]["id"] == target)
        best = rerank(query, pool, 1)
        if best and best[0]["id"] == target:
            hybrid += 1
        else:
            print(
                "Top passage miss:",
                query,
                "received",
                best[0]["content"] if best else "no match",
            )
    print(
        f"{name} top-1 over {len(queries)} questions: dense {dense}, reranked {hybrid}."
    )


if __name__ == "__main__":
    main()
