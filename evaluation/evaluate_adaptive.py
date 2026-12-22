"""Paired agent evaluation. All fixtures use isolated in-memory stores."""

import argparse
import asyncio
import json
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import log2
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from unittest.mock import patch

from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.agent.service import AgentService
from app.core.config import settings
from app.database.base import Base
from app.models import Memory, User
from app.services.adaptive_memory import terms
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService
from app.services.memory_consolidation_service import MemoryConsolidationService
from app.services.qdrant_service import QdrantService

# id, kind, text, age in days, importance, confirmations, past accesses
FIXTURES = [
    (1, "PREFERENCE", "I prefer Go for backend development.", 4, 0.45, 3, 5),
    (2, "PREFERENCE", "I prefer TypeScript for frontend development.", 50, 0.8, 1, 1),
    (3, "PREFERENCE", "I prefer Python for data science.", 90, 0.9, 1, 20),
    (4, "PREFERENCE", "I prefer PostgreSQL for relational databases.", 20, 0.5, 2, 0),
    (5, "SKILL", "I am learning Redis.", 2, 0.5, 2, 1),
    (6, "SKILL", "I am learning Redis for caching.", 4, 0.5, 3, 2),
    (7, "SKILL", "I am learning networking.", 230, 0.6, 1, 2),
    (8, "GOAL", "My career goal is to become a cloud architect.", 14, 0.5, 2, 1),
    (9, "GOAL", "My goal is to run a marathon.", 140, 0.65, 1, 0),
    (10, "FACT", "I live in Mysuru.", 18, 0.5, 1, 0),
    (11, "PROJECT", "I am building a project called Polaris.", 3, 0.55, 1, 0),
    (12, "INTEREST", "I enjoy gardening.", 12, 0.5, 1, 1),
    (13, "FACT", "My name is Mira.", 10, 0.5, 1, 0),
    (14, "FACT", "I live in Oslo.", 1, 1, 7, 100),
    (15, "PREFERENCE", "I prefer Java for backend development.", 1, 1, 7, 100),
    (16, "SKILL", "I am learning Elixir.", 1, 1, 7, 100),
    (17, "FACT", "My name is Lila.", 1, 1, 7, 100),
]
INACTIVE = {14: "ARCHIVED", 15: "SUPERSEDED", 16: "CONFLICTED"}
FOREIGN = 17

# Expected source IDs and answer substrings are never included in generation prompts.
CASES = [
    ("What do I prefer for backend development?", 1, [1], ["Go"]),
    ("What is my preferred language for frontend development?", 1, [2], ["TypeScript"]),
    ("What do I prefer for data science?", 1, [3], ["Python"]),
    ("What do I prefer for relational databases?", 1, [4], ["PostgreSQL"]),
    (
        "What are my preferences?",
        4,
        [1, 2, 3, 4],
        ["Go", "Python", "TypeScript", "PostgreSQL"],
    ),
    ("What am I learning for caching?", 1, [6], ["Redis"]),
    ("What skills do I have?", 3, [5, 6, 7], ["Redis", "networking"]),
    ("What is my career goal?", 1, [8], ["cloud architect"]),
    ("What are my goals?", 2, [8, 9], ["cloud architect", "marathon"]),
    ("What projects am I working on?", 1, [11], ["Polaris"]),
    ("What are my interests?", 1, [12], ["gardening"]),
    ("Do you remember where I live?", 1, [10], ["Mysuru"]),
    ("What is my name?", 1, [13], ["Mira"]),
    ("Do you remember Redis caching?", 2, [6], ["Redis", "caching"]),
    ("Do you remember my favorite planet?", 2, [], []),
]


def lexical_vector(text):
    vector = [0.0] * 384
    for word in terms(text) - {
        "i",
        "am",
        "my",
        "is",
        "do",
        "what",
        "you",
        "remember",
        "where",
        "for",
        "a",
        "in",
    }:
        vector[int.from_bytes(sha256(word.encode()).digest()[:4], "big") % 384] += 1
    return vector


def seed(db, vectors, embed):
    now = datetime.now(timezone.utc)
    db.add_all(
        User(id=i, email=f"fixture{i}@example.org", password_hash="unused")
        for i in (1, 2)
    )
    db.flush()
    for key, kind, content, days, importance, count, accesses in FIXTURES:
        owner = 2 if key == FOREIGN else 1
        db.add(
            Memory(
                id=key,
                user_id=owner,
                memory_type=kind,
                content=content,
                status=INACTIVE.get(key, "ACTIVE"),
                created_at=now - timedelta(days=days),
                last_confirmed_at=now - timedelta(days=days),
                importance_score=importance,
                confirmation_count=count,
                access_count=accesses,
            )
        )
        vectors.upsert_memory(key, owner, content, kind, embed(content))
    db.commit()
    result = MemoryConsolidationService(db).create_consolidation(1, [5, 6])
    if not result["success"]:
        raise RuntimeError(result["reason"])


def metrics(ids, expected, k):
    if not expected:
        return {"empty_correct": not ids}
    ideal = sum(1 / log2(i + 2) for i in range(min(k, len(expected))))
    gains = [1 / log2(i + 2) for i, key in enumerate(ids[:k]) if key in expected]
    return {
        "recall_at_k": len(set(ids[:k]) & set(expected)) / len(expected),
        "ndcg_at_k": sum(gains) / ideal,
    }


async def run_case(row, adaptive, live):
    question, k, expected, keywords = row
    with ExitStack() as stack:
        # Preserve the original ranking-only comparison.
        stack.enter_context(patch.object(settings,"MEMORY_DYNAMIC_ALLOCATION",False))
        # Recreate the same state for each question so prior access counts cannot bias comparisons.
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        stack.callback(engine.dispose)
        Base.metadata.create_all(engine)
        db = stack.enter_context(Session(engine))
        client = QdrantClient(":memory:")
        stack.callback(client.close)
        stack.enter_context(
            patch("app.services.qdrant_service.QdrantClient", return_value=client)
        )
        stack.enter_context(patch.object(settings, "MEMORY_ADAPTIVE_RANKING", adaptive))
        if live:
            embed = EmbeddingService().generate_embedding
        else:
            embed = lexical_vector
            mock = stack.enter_context(
                patch("app.services.memory_service.EmbeddingService")
            )
            mock.return_value.generate_embedding.side_effect = embed
            stack.enter_context(
                patch.object(LLMService, "generate", return_value="offline stub")
            )
        vectors = QdrantService()
        vectors.create_memory_collection()
        seed(db, vectors, embed)
        agent = AgentService()
        start = perf_counter()
        result = await agent.run(db, 1, question, top_k=k)
        elapsed = (perf_counter() - start) * 1000
        steps = result["results"]
        if [s.tool_name for s in steps] != ["memory_search", "generate"] or not all(
            s.success for s in steps
        ):
            raise RuntimeError([(s.tool_name, s.error) for s in steps])
        search, generation = steps
        # Consolidation keeps the highest ranked source as anchor.
        ids = []
        for entry in search.data:
            ids.append(entry["id"])
            ids.extend(
                i for i in entry.get("source_memory_ids", []) if i != entry["id"]
            )
        ranked = search.metadata["ranked_source_ids"]
        if sorted(ranked) != sorted(ids):
            raise AssertionError("Consolidation lost or introduced a source")
        if (
            set(ids) & (set(INACTIVE) | {FOREIGN})
            or len(ids) != len(set(ids))
            or len(ids) > k
        ):
            raise AssertionError(f"Source invariant failed for {question}")
        answer = result["answer"]
        return dict(
            question=question,
            k=k,
            expected_ids=expected,
            source_ids=ranked,
            mode=search.metadata["search_mode"],
            **metrics(ranked, expected, k),
            context_chars=search.metadata["context_chars"],
            retrieval_ms=round(search.execution_time_ms, 4),
            agent_ms=round(elapsed, 4),
            prompt_tokens=generation.metadata.get("prompt_tokens"),
            answer=answer if live else None,
            answer_keyword_hit=(
                all(terms(w) <= terms(answer) for w in keywords)
                if live and keywords
                else None
            ),
        )


async def evaluate(live=False):
    report = dict(
        mode="live" if live else "offline",
        dataset="synthetic-v1",
        embedding=EmbeddingService.MODEL_NAME if live else "lexical hash fixture",
        model=settings.OLLAMA_MODEL if live else None,
        context_limit=settings.MEMORY_CONTEXT_CHARS,
        storage="SQLite and Qdrant local, in memory",
    )
    results = {"baseline": [], "adaptive": []}
    for idx, case in enumerate(CASES):
        # Alternate which policy runs first to distribute warm cache effects.
        for flag in (bool(idx % 2), not bool(idx % 2)):
            results["adaptive" if flag else "baseline"].append(
                await run_case(case, flag, live)
            )
    for name, rows in results.items():
        summary = {}
        for key in (
            "recall_at_k",
            "ndcg_at_k",
            "empty_correct",
            "context_chars",
            "prompt_tokens",
            "answer_keyword_hit",
            "retrieval_ms",
            "agent_ms",
        ):
            values = [r[key] for r in rows if r.get(key) is not None]
            stat = median if key.endswith("_ms") else mean
            summary[("median_" if stat is median else "mean_") + key] = (
                round(stat(values), 5) if values else None
            )
        report[name] = {"summary": summary, "cases": rows}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use MiniLM and configured Ollama with synthetic data",
    )
    args = parser.parse_args()
    result = asyncio.run(evaluate(args.live))
    path = Path(__file__).parent / "results" / f"adaptive_{result['mode']}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for policy in ("baseline", "adaptive"):
        print(policy, result[policy]["summary"])
    print(path)
