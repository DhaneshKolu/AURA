"""Exercise upload, indexing and /chat with real embeddings and isolated stores.

Use --live for the configured Ollama. The default substitutes generation only.
Use --outline-only to test the explicit format path without either model.
"""

import argparse
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.agent.semantic import semantic_planner
from app.core.config import settings
from app.services.llm_service import LLMService

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_memory_flow import StudyCase, tasks  # noqa: E402

NOTES = (
    (
        "Engineering Mathematics. A matrix determinant equals the product of its eigenvalues. "
        "Matrix rank is the dimension of the column space. "
    )
    * 11
    + (
        "Algorithms. A binary heap supports insertion in logarithmic time. "
        "Building a binary heap takes linear time. "
    )
    * 11
    + (
        "Database theory. A transaction schedule is conflict serializable if its precedence graph has no cycles. "
        "Strict locking prevents cascading rollbacks. "
    )
    * 10
)


OUTLINE = "Make a short outline of the important points in here."


def check_outline(suite, reply):
    """Check what the student received, including coverage and citation order."""
    suite.assertEqual(reply["steps"][-1]["tool"], "summarize")
    suite.assertIn(reply["steps"][-1]["method"], {"outline", "extractive"})
    suite.assertIsNone(
        reply["routing"], "An explicit outline must skip intent inference"
    )
    bullets = [line for line in reply["answer"].splitlines() if line.startswith("•")]
    suite.assertEqual(len(bullets), 3, reply["answer"])
    for line in bullets:
        match = re.fullmatch(r"• (.+) \[(\d+)\]", line)
        suite.assertIsNotNone(match, line)
        number = int(match[2])
        suite.assertTrue(1 <= number <= len(reply["sources"]), line)
        suite.assertIn(match[1], reply["sources"][number - 1]["content"])
    for subject in ("matrix", "heap", "transaction|locking"):
        suite.assertRegex(reply["answer"].lower(), subject)


def run(live, *, outline_only=False):
    original = LLMService.generate
    suite = StudyCase()
    try:
        suite.setUp()
        suite.enterContext(patch.object(settings, "SEMANTIC_ROUTING", True))
        if outline_only:
            # Upload and chunk the same fixture, but no weights are required.
            encoder = suite.enterContext(patch.object(tasks, "EmbeddingService"))
            encoder.return_value.embed_texts.side_effect = lambda batch: [
                [1.0] + [0.0] * 383 for _ in batch
            ]
            suite.enterContext(
                patch.object(
                    semantic_planner,
                    "decide",
                    side_effect=AssertionError("Unexpected intent inference"),
                )
            )
            suite.generate.side_effect = AssertionError("Unexpected generation")
        elif live:
            suite.enterContext(patch.object(LLMService, "generate", original))
        folder = suite.enterContext(TemporaryDirectory())
        suite.enterContext(patch("app.documents.router.STORAGE_DIR", Path(folder)))
        suite.enterContext(
            patch.object(
                tasks.process_document, "delay", side_effect=tasks.process_document.run
            )
        )
        print(
            "Synthetic indexing vectors" if outline_only else "Real encoder",
            "with embedded Qdrant and synthetic uploads. Generation:",
            settings.OLLAMA_MODEL if live else "stub",
            flush=True,
        )

        def upload(name, content):
            response = suite.client.post(
                "documents/upload",
                files={"file": (name, content.encode(), "text/plain")},
            )
            suite.assertEqual(response.status_code, 201, response.text)
            return response.json()["id"]

        notes = upload("revision.txt", NOTES)
        plants = upload(
            "biology.txt",
            "Chlorophyll in plants absorbs light for photosynthesis. " * 14,
        )

        def ask(
            question, doc=notes, cid=None, *, expected=None, stub="Answer stub [1]"
        ):
            suite.generate.return_value = stub
            response = suite.client.post(
                "chat",
                json={
                    "question": question,
                    "document_id": doc,
                    "conversation_id": cid,
                    "mode": "study",
                    "top_k": 2,
                },
            )
            suite.assertEqual(response.status_code, 200, response.text)
            reply = response.json()
            step = reply["steps"][-1]
            print(
                question,
                "->",
                step["tool"],
                step["method"],
                reply["routing"],
                reply["processing_ms"],
                "ms",
                flush=True,
            )
            if live:
                print(reply["answer"], flush=True)
            suite.assertTrue(all(s["document_id"] == doc for s in reply["sources"]))
            if expected:
                suite.assertTrue(reply["sources"])
                suite.assertIn(expected, reply["sources"][0]["content"].lower())
            return reply

        short = ask(OUTLINE)
        check_outline(suite, short)
        if outline_only:
            suite.generate.assert_not_called()
            print(short["answer"])
            print("Outline and citation checks passed without model calls.")
            return

        overview = ask("What should I take away from reading this?")
        suite.assertEqual(overview["steps"][-1]["tool"], "summarize")
        first = ask(
            "How do eigenvalues relate to the determinant?", expected="eigenvalues"
        )
        cid = first["conversation_id"]
        ask("What is a binary heap?", cid=cid, expected="binary heap")
        comparison = ask(
            "How do those two stack up against each other?",
            cid=cid,
            stub="The determinant relates to eigenvalues [2]. Heap insertion takes logarithmic time [1].",
        )
        suite.assertEqual(comparison["routing"]["intent"], "compare")
        suite.assertEqual(len(comparison["sources"]), 2)
        suite.assertIn("eigenvalues", comparison["sources"][1]["content"].lower())
        subject = ask("Explain binary heaps", expected="binary heap")
        cid = subject["conversation_id"]
        follow = ask(
            "Then why is it used?",
            cid=cid,
            expected="binary heap",
            stub="A binary heap supports insertion in logarithmic time [1].",
        )
        suite.assertEqual(follow["routing"]["intent"], "follow")
        switched = ask("What would happen if it failed?", plants, cid)
        suite.assertFalse(switched["sources"])
        suite.assertEqual(switched["steps"][-1]["method"], "clarify")
        for doc, term in [(notes, "eigenvalues"), (plants, "chlorophyll")]:
            deeper = ask(
                "can you explain the things somewhat deeper",
                doc,
                stub="Intuition is innate and comes from within.",
            )
            suite.assertTrue(deeper["sources"])
            suite.assertNotIn("intuition", deeper["answer"].lower())
            if not live:
                suite.assertIn(term, deeper["answer"].lower())
        if live:
            # Standalone diagnostic. Preserve visibility of the raw model vote
            # even though this format now has an unambiguous direct route.
            vote, _ = semantic_planner.resolve(OUTLINE, [])
            print(
                f"Standalone Ollama intent for the outline: {vote} (expected overview)."
            )
            if vote != "overview":
                print("Resolver mismatch. The explicit request took priority in chat.")
        print(
            "Routing and source checks passed. Inspect live answers for accuracy and usefulness."
        )
    finally:
        suite.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--live",
        action="store_true",
        help="Generate and print actual answers using Ollama",
    )
    mode.add_argument(
        "--outline-only",
        action="store_true",
        help="Run the cited outline regression without model weights",
    )
    args = parser.parse_args()
    run(args.live, outline_only=args.outline_only)
