"""Run from repo root. Reuses isolated test stores, never the app's real user data."""

import sys
import argparse
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch
from tempfile import TemporaryDirectory
from sqlalchemy import event

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_memory_flow import MemoryFlow, tasks


def live_probe():
    """Separate the cost of inference from repeatable database measurements."""
    from app.services.embedding_service import EmbeddingService
    from app.agent.tools.summarization import SummarizationTool
    from app.agent.schemas import ToolContext
    import asyncio

    print("Live local models - synthetic text only", flush=True)
    passages = [
        "TCP delivers ordered data over connections. UDP sends datagrams without delivery guarantees. DNS resolves domain names into addresses. "
        * 7,
        "Routers forward packets using routing tables. Switches learn hardware addresses. DHCP distributes network configuration to hosts. "
        * 7,
    ]
    t = perf_counter()
    encoder = EmbeddingService()
    print("Encoder startup ms", round((perf_counter() - t) * 1000, 2), flush=True)
    print("Encoder breakdown", encoder.startup, flush=True)
    t = perf_counter()
    reused = EmbeddingService()
    assert reused.model is encoder.model
    print("Same-process reuse ms", round((perf_counter() - t) * 1000, 3), flush=True)
    for n in [1, 32, 32]:
        t = perf_counter()
        vectors = encoder.embed_texts([passages[i % 2] for i in range(n)])
        assert len(vectors) == n
        print("Batch", n, "ms", round((perf_counter() - t) * 1000, 2), flush=True)
    for _ in range(2):
        context = ToolContext(
            user_id=1,
            query="Write a detailed summary of my documents.",
            metadata={
                "chunks": [
                    dict(content=t, chunk_index=i) for i, t in enumerate(passages)
                ]
            },
        )
        t = perf_counter()
        answer = asyncio.run(SummarizationTool().execute(context))
        print(
            "AI summary",
            answer.metadata["method"],
            "ms",
            round((perf_counter() - t) * 1000, 2),
            flush=True,
        )
        print(answer.data["summary"])
        print("Summary components", answer.metadata, flush=True)


def main():
    suite = MemoryFlow()
    try:
        suite.setUp()
        client = suite.client
        folder = suite.enterContext(TemporaryDirectory())
        suite.enterContext(patch("app.documents.router.STORAGE_DIR", Path(folder)))
        dispatch = suite.enterContext(patch.object(tasks.process_document, "delay"))

        class Encoder:
            calls = 0

            def embed_texts(self, texts):
                Encoder.calls += 1
                return [[1.0] + [0.0] * 383] * len(texts)

            def embed_text(self, text):
                return self.embed_texts([text])[0]

        for module in ("app.workers.tasks", "app.services.retrieval_service"):
            suite.enterContext(patch(module + ".EmbeddingService", Encoder))
        size = 10 * 1024**2
        print(
            "Synthetic vectors, stub model, inline worker, embedded Qdrant. DB:",
            suite.sessions.kw["bind"].dialect.name,
        )
        for n in [1024, 1024**2, size, size + 1]:
            section = b"TCP delivers ordered data over connections. UDP sends datagrams without delivery guarantees. DNS resolves domain names into addresses. ARP maps network addresses to hardware addresses. DHCP distributes network configuration to hosts. "
            data = (
                (section * (n // len(section) + 1))[: n - 80]
                + b" In conclusion, packet switching lets networks share capacity effectively.".ljust(
                    80
                )
            )
            start = perf_counter()
            upload = client.post(
                "documents/upload", files={"file": ("network.txt", data, "text/plain")}
            )
            print(
                "Upload",
                n,
                upload.status_code,
                round((perf_counter() - start) * 1000, 2),
            )
            if n > size:
                assert upload.status_code == 400
                break
            assert upload.status_code == 201, upload.text
            doc = upload.json()["id"]
            dispatch.assert_called_with(doc)
            counts = []

            def count(conn, cursor, sql, *args):
                if "INSERT INTO" in sql:
                    counts.append(1)

            engine = suite.sessions.kw["bind"]
            event.listen(engine, "before_cursor_execute", count)
            Encoder.calls = 0
            start = perf_counter()
            tasks.process_document.run(doc)
            event.remove(engine, "before_cursor_execute", count)
            print(
                "Index ms",
                round((perf_counter() - start) * 1000, 2),
                "encoder calls",
                Encoder.calls,
                "insert statements",
                len(counts),
            )
            assert client.get(f"documents/{doc}").json()["status"] == "completed"
            summaries = []
            for question in [
                "say about the document",
                "Where should I start?",
                "Summarize my documents.",
                "quiz me",
                "Create flashcards from my documents.",
                "Create a study plan for me",
                "Quiz me on that",
            ]:
                times = []
                suite.generate.reset_mock()
                suite.generate.return_value = "STUB"
                before = Encoder.calls
                for i in range(10):
                    payload = {"question": question, "document_id": doc}
                    if question == "Quiz me on that":
                        payload["conversation_id"] = summaries[i]["conversation_id"]
                    start = perf_counter()
                    response = client.post("chat", json=payload)
                    times.append((perf_counter() - start) * 1000)
                    assert response.status_code == 200, response.text
                    result = response.json()
                    assert not suite.generate.called
                    assert Encoder.calls == before
                    if question in {"say about the document", "Where should I start?"}:
                        assert (
                            result["sources"]
                            and result["steps"][-1]["tool"] == "summarize"
                        )
                        assert {
                            source["document_id"] for source in result["sources"]
                        } == {doc}
                        if question == "Where should I start?":
                            assert "Start with" in result["answer"]
                    elif question.startswith("Summarize"):
                        assert "packet switching" in result["answer"]
                        summaries.append(result)
                    elif question == "Quiz me on that":
                        assert result["quiz"] and result["sources"]
                        assert all(
                            s in summaries[i]["sources"] for s in result["sources"]
                        )
                    elif "flashcards" in question:
                        assert len(result["flashcards"]) == 5
                    elif question == "quiz me":
                        assert len(result["quiz"]) == 5
                    else:
                        assert "Day 7" in result["answer"]
                print(
                    question,
                    "median/max ms",
                    round(median(times), 2),
                    round(max(times), 2),
                    "model calls",
                    suite.generate.call_count,
                    "prompt chars",
                    len(suite.generate.call_args.args[0])
                    if suite.generate.called
                    else 0,
                    "bytes",
                    len(response.content),
                    "end sampled",
                    any("packet switching" in r["content"] for r in result["sources"]),
                )
        for text in [
            "I am learning Redis.",
            "I am learning Redis.",
            "I prefer Java for backend development.",
            "I no longer prefer Java for backend development.",
        ]:
            suite.generate.return_value = '{"relationship":"INDEPENDENT"}'
            start = perf_counter()
            status = tasks.process_memory.run(1, text)
            print(text, status, round((perf_counter() - start) * 1000, 2))
        print(
            [
                (m["content"], m["status"], m.get("confirmation_count"))
                for m in client.get("memories").json()
            ]
        )
        suite.generate.reset_mock()
        suite.generate.side_effect = AssertionError(
            "Unexpected generation during direct recall"
        )
        start = perf_counter()
        result = client.post("chat", json={"question": "What am I learning?"}).json()
        print("Recall ms", round((perf_counter() - start) * 1000, 2), result["steps"])
        suite.generate.assert_not_called()
        assert result["answer"] == "You are learning Redis.", result["answer"]
        print("Chat recall (no generation)", result["answer"])
    finally:
        suite.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="Also time MiniLM and Ollama separately on synthetic passages.",
    )
    parser.add_argument(
        "--models-only",
        action="store_true",
        help="Time MiniLM and two Ollama summaries without the database stress run",
    )
    args = parser.parse_args()
    if not args.models_only:
        main()
    if args.live or args.models_only:
        live_probe()
