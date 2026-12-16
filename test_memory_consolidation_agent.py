
import os
import time
import asyncio
import json

from unittest.mock import patch

from app.database.session import SessionLocal
from app.models.user import User
from app.agent.schemas import ToolContext

from app.agent.tools.memory_search import (
    MemorySearchTool,
)

from app.services.memory_service import (
    MemoryService,
)

from app.services.memory_consolidation_service import (
    MemoryConsolidationService,
)

from app.services.memory_consolidation_retrieval_service import (
    MemoryConsolidationRetrievalService,
)


USER_ID = int(
    os.environ.get(
        "CONSOLIDATION_TEST_USER_ID",
        "0",
    )
)

TEST_EMAIL = "memory.consolidation@example.com"

EXPECTED = "I am learning Redis for caching."


async def run():

    db = SessionLocal()

    passed = []

    timings = {}

    def check(label):

        passed.append(label)

        print(f"{len(passed)}. {label}: PASS")

    try:

        # =========================================
        # SAFETY CHECKS
        # =========================================

        user = db.query(User).filter(
            User.id == USER_ID,
            User.email == TEST_EMAIL,
        ).first()

        if USER_ID <= 0 or user is None:

            raise ValueError("Invalid test account")

        memory_service = MemoryService(db)

        memories = memory_service.get_user_memories(
            user_id=USER_ID
        )

        assert len(memories) == 2

        assert all(
            memory.status == "ACTIVE"
            and memory.memory_type == "SKILL"
            for memory in memories
        )

        assert {
            memory.content for memory in memories
        } == {
            "I am learning Redis.",
            EXPECTED,
        }

        source_ids = sorted(
            memory.id for memory in memories
        )

        consolidation_service = (
            MemoryConsolidationService(db)
        )

        tool = MemorySearchTool()

        async def search(query, top_k=5):

            context = ToolContext(
                user_id=USER_ID,
                query=query,
                top_k=top_k,
                metadata={"db": db},
            )

            start = time.perf_counter()

            result = await tool.execute(context)

            elapsed = (
                time.perf_counter() - start
            ) * 1000

            assert result.success, result.error

            return result, elapsed

        print("\n=== AGENT CONSOLIDATION TEST ===\n")

        # =========================================
        # 1. BASELINE WITHOUT CONSOLIDATION
        # =========================================

        with patch.object(
            MemoryConsolidationRetrievalService,
            "get_candidates",
            return_value=[],
        ):

            baseline, elapsed = await search(
                "What are my skills?"
            )

        timings["baseline_category_ms"] = elapsed

        assert len(baseline.data) == 2

        assert (
            baseline.metadata["search_mode"]
            == "memory_type"
        )

        check("Baseline category retrieval")

        # =========================================
        # 2. CREATE OR REUSE CONSOLIDATION
        # =========================================

        created = (
            consolidation_service.create_consolidation(
                user_id=USER_ID,
                source_ids=source_ids,
            )
        )

        assert created["success"], created

        assert created["content"] == EXPECTED

        consolidation_id = created[
            "consolidation_id"
        ]

        check("Consolidation available")

        # =========================================
        # 3. CATEGORY-BASED CONSOLIDATION
        # =========================================

        category, elapsed = await search(
            "What are my skills?"
        )

        timings["optimized_category_ms"] = elapsed

        assert len(category.data) == 1

        assert category.data[0]["content"] == EXPECTED

        assert category.data[0]["is_consolidated"]

        assert (
            category.metadata["search_mode"]
            == "memory_type"
        )

        assert category.metadata["memory_type"] == "SKILL"

        check("Category-based consolidation")

        # =========================================
        # 4. PROVENANCE IN TOOL OUTPUT
        # =========================================

        assert (
            category.data[0]["consolidation_id"]
            == consolidation_id
        )

        assert (
            category.data[0]["source_memory_ids"]
            == source_ids
        )

        check("Agent output provenance")

        # =========================================
        # 5. COMPRESSION METRICS
        # =========================================

        metrics = category.metadata["consolidation"]

        assert metrics["original_count"] == 2

        assert metrics["optimized_count"] == 1

        assert metrics["consolidations_used"] == 1

        assert metrics["original_word_count"] == 10

        assert metrics["optimized_word_count"] == 6

        assert metrics["word_reduction_percentage"] == 40.0

        check("Agent context compression")

        # =========================================
        # 6. SEMANTIC CONSOLIDATION
        # =========================================

        semantic_query = "I am learning Redis."

        assert (
            tool._detect_memory_type(semantic_query)
            is None
        )

        semantic, elapsed = await search(
            semantic_query
        )

        timings["optimized_semantic_ms"] = elapsed

        assert (
            semantic.metadata["search_mode"]
            == "semantic"
        )

        assert len(semantic.data) == 1, semantic.data

        assert semantic.data[0]["is_consolidated"]

        assert semantic.data[0]["content"] == EXPECTED

        assert (
            semantic.metadata["consolidation"]
            ["consolidations_used"] == 1
        )

        check("Semantic-based consolidation")

        # =========================================
        # 7. PARTIAL RETRIEVAL FALLBACK
        # =========================================

        partial, elapsed = await search(
            "What are my skills?",
            top_k=1,
        )

        timings["partial_retrieval_ms"] = elapsed

        assert len(partial.data) == 1

        assert not partial.data[0].get(
            "is_consolidated",
            False,
        )

        assert (
            partial.metadata["consolidation"]
            ["consolidations_used"] == 0
        )

        check("Partial retrieval fallback")

        # =========================================
        # 8. OPTIMIZATION FAILURE FALLBACK
        # =========================================

        with patch.object(
            MemoryConsolidationRetrievalService,
            "optimize_context",
            side_effect=RuntimeError(
                "Simulated optimization failure"
            ),
        ):

            fallback, _ = await search(
                "What are my skills?"
            )

        assert len(fallback.data) == 2

        assert (
            fallback.metadata["consolidation"]
            ["optimization_failed"] is True
        )

        check("Optimization failure fallback")

        # =========================================
        # 9. ORIGINAL MEMORIES PRESERVED
        # =========================================

        remaining = memory_service.get_user_memories(
            user_id=USER_ID
        )

        assert len(remaining) == 2

        assert sorted(
            memory.id for memory in remaining
        ) == source_ids

        assert {
            memory.content for memory in remaining
        } == {
            "I am learning Redis.",
            EXPECTED,
        }

        check("Original memories preserved")

        # =========================================
        # FINAL SUMMARY
        # =========================================

        print("\n=== CONSOLIDATED TOOL OUTPUT ===\n")

        print(json.dumps(
            category.data,
            indent=2,
        ))

        print("\n=== COMPRESSION METRICS ===\n")

        print(json.dumps(
            metrics,
            indent=2,
        ))

        print("\n=== LATENCY METRICS ===\n")

        for name, elapsed in timings.items():

            print(f"{name}: {elapsed:.3f} ms")

        assert len(passed) == 9

        print(f"\nScenarios passed: {len(passed)}/9")

        print(
            "\nALL AGENT CONSOLIDATION "
            "TESTS PASSED"
        )

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()


if __name__ == "__main__":

    asyncio.run(run())
