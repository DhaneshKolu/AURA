
import os
import time
import json

from app.database.session import SessionLocal

from app.models.user import User
from app.models.memory import Memory

from app.models.memory_consolidation import (
    MemoryConsolidation,
)

from app.models.memory_consolidation_source import (
    MemoryConsolidationSource,
)

from app.services.memory_service import (
    MemoryService,
)

from app.services.memory_source_fingerprint import (
    MemorySourceFingerprint,
)

from app.services.memory_consolidation_service import (
    MemoryConsolidationService,
)

from app.services.memory_consolidation_candidate_service import (
    MemoryConsolidationCandidateService,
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

FIRST = "I am learning Redis."

SECOND = "I am learning Redis for caching."

THIRD = "I am learning Redis for sessions."

UPDATED = "I am learning Redis for messaging."

EXPECTED = (
    "I am learning Redis for caching and sessions."
)


def run():

    db = SessionLocal()

    passed = []

    timings = {}

    def check(label):

        passed.append(label)

        print(
            f"{len(passed)}. {label}: PASS"
        )

    try:

        # =============================================
        # SAFETY CHECKS
        # =============================================

        user = (
            db.query(User)
            .filter(
                User.id == USER_ID,
                User.email == TEST_EMAIL,
            )
            .first()
        )

        if USER_ID <= 0 or user is None:

            raise ValueError(
                "Invalid consolidation test account"
            )

        existing_memories = (
            db.query(Memory)
            .filter(
                Memory.user_id == USER_ID
            )
            .count()
        )

        existing_consolidations = (
            db.query(MemoryConsolidation)
            .filter(
                MemoryConsolidation.user_id
                == USER_ID
            )
            .count()
        )

        if (
            existing_memories
            or existing_consolidations
        ):

            raise ValueError(
                "Test account must be empty"
            )

        memory_service = MemoryService(db)

        consolidation_service = (
            MemoryConsolidationService(db)
        )

        retrieval_service = (
            MemoryConsolidationRetrievalService(db)
        )

        candidate_service = (
            MemoryConsolidationCandidateService(
                memory_service
            )
        )

        def get_consolidation(consolidation_id):

            return (
                db.query(MemoryConsolidation)
                .filter(
                    MemoryConsolidation.id
                    == consolidation_id,

                    MemoryConsolidation.user_id
                    == USER_ID,
                )
                .populate_existing()
                .first()
            )

        def get_sources(consolidation_id):

            return (
                db.query(MemoryConsolidationSource)
                .filter(
                    MemoryConsolidationSource
                    .consolidation_id
                    == consolidation_id,

                    MemoryConsolidationSource.user_id
                    == USER_ID,
                )
                .order_by(
                    MemoryConsolidationSource
                    .source_memory_id
                )
                .populate_existing()
                .all()
            )

        def get_retrieved():

            memories = (
                memory_service
                .get_user_memories_by_type(
                    user_id=USER_ID,
                    memory_type="SKILL",
                )
            )

            return [
                {
                    "id": memory.id,
                    "content": memory.content,
                    "memory_type": memory.memory_type,
                    "importance_score":
                        memory.importance_score,
                    "access_count":
                        memory.access_count,
                    "score": None,
                }
                for memory in memories
            ]

        print(
            "\n=== MEMORY CONSOLIDATION INTEGRATION ===\n"
        )

        # =============================================
        # 1. CREATE ORIGINAL MEMORIES
        # =============================================

        source_ids = []

        start = time.perf_counter()

        for content in [
            FIRST,
            SECOND,
            THIRD,
        ]:

            memory = memory_service.create_memory(
                user_id=USER_ID,
                content=content,
                memory_type="SKILL",
            )

            assert memory.status == "ACTIVE"

            assert memory.content == content

            source_ids.append(memory.id)

            print(
                f"Source {memory.id}: "
                f"{memory.content}"
            )

        timings["source_creation_ms"] = (
            time.perf_counter() - start
        ) * 1000

        assert len(set(source_ids)) == 3

        source_ids.sort()

        check("Original memory creation")

        # =============================================
        # 2. CANDIDATE DISCOVERY
        # =============================================

        start = time.perf_counter()

        candidates = (
            candidate_service.select_candidates(
                user_id=USER_ID,
                anchor_memory_id=source_ids[0],
                top_k=5,
                similarity_threshold=-1.0,
            )
        )

        timings["candidate_discovery_ms"] = (
            time.perf_counter() - start
        ) * 1000

        candidate_ids = {
            item["memory"].id
            for item in candidates
        }

        assert candidate_ids == set(
            source_ids[1:]
        )

        for candidate in candidates:

            print(
                f"Candidate: "
                f"{candidate['memory'].id} | "
                f"score={candidate['score']:.4f}"
            )

        check("Candidate discovery")

        # =============================================
        # 3. CREATE CONSOLIDATION
        # =============================================

        start = time.perf_counter()

        created = (
            consolidation_service
            .create_consolidation(
                user_id=USER_ID,
                source_ids=source_ids,
            )
        )

        timings["consolidation_creation_ms"] = (
            time.perf_counter() - start
        ) * 1000

        assert created["success"], created

        assert created["action"] == "CREATE"

        assert created["content"] == EXPECTED

        consolidation_id = created[
            "consolidation_id"
        ]

        consolidation = get_consolidation(
            consolidation_id
        )

        assert consolidation is not None

        assert consolidation.status == "ACTIVE"

        assert consolidation.source_count == 3

        assert consolidation.validated_at is not None

        check("Consolidation persistence")

        # =============================================
        # 4. VERIFY PROVENANCE
        # =============================================

        sources = get_sources(
            consolidation_id
        )

        assert len(sources) == 3

        assert [
            source.source_memory_id
            for source in sources
        ] == source_ids

        for source in sources:

            memory = memory_service.get_memory(
                user_id=USER_ID,
                memory_id=source.source_memory_id,
            )

            assert memory is not None

            assert source.user_id == USER_ID

            assert (
                source.source_content_hash
                == MemorySourceFingerprint
                .from_memory(memory)
            )

        manifest = json.loads(
            consolidation.validation_details
        )

        assert manifest["valid"] is True

        assert manifest["source_ids"] == source_ids

        assert manifest["preservation_rate"] == 100.0

        assert (
            manifest["unsupported_information_rate"]
            == 0.0
        )

        check("Provenance and validation integrity")

        # =============================================
        # 5. DUPLICATE CONSOLIDATION REUSE
        # =============================================

        start = time.perf_counter()

        reused = (
            consolidation_service
            .create_consolidation(
                user_id=USER_ID,
                source_ids=list(
                    reversed(source_ids)
                ),
            )
        )

        timings["consolidation_reuse_ms"] = (
            time.perf_counter() - start
        ) * 1000

        assert reused["success"]

        assert reused["action"] == "REUSE"

        assert (
            reused["consolidation_id"]
            == consolidation_id
        )

        check("Duplicate consolidation reuse")

        # =============================================
        # 6. ORIGINAL MEMORIES PRESERVED
        # =============================================

        originals = get_retrieved()

        assert len(originals) == 3

        assert {
            item["id"]
            for item in originals
        } == set(source_ids)

        assert {
            item["content"]
            for item in originals
        } == {
            FIRST,
            SECOND,
            THIRD,
        }

        check("Original memories preserved")

        # =============================================
        # 7. RETRIEVAL-TIME REVALIDATION
        # =============================================

        start = time.perf_counter()

        validation = (
            retrieval_service.validate_consolidation(
                user_id=USER_ID,
                consolidation=get_consolidation(
                    consolidation_id
                ),
            )
        )

        timings["retrieval_validation_ms"] = (
            time.perf_counter() - start
        ) * 1000

        assert validation["valid"], validation

        check("Retrieval-time validation")

        # =============================================
        # 8. CONTEXT COMPRESSION
        # =============================================

        start = time.perf_counter()

        optimized, metrics = (
            retrieval_service.optimize_context(
                user_id=USER_ID,
                retrieved=originals,
            )
        )

        timings["context_optimization_ms"] = (
            time.perf_counter() - start
        ) * 1000

        assert len(optimized) == 1

        assert optimized[0]["content"] == EXPECTED

        assert optimized[0]["is_consolidated"]

        assert (
            optimized[0]["source_memory_ids"]
            == source_ids
        )

        assert metrics["original_word_count"] == 16

        assert metrics["optimized_word_count"] == 8

        assert (
            metrics["word_reduction_percentage"]
            == 50.0
        )

        check("Context compression")

        # =============================================
        # 9. PARTIAL RETRIEVAL FALLBACK
        # =============================================

        partial = originals[:2]

        optimized_partial, partial_metrics = (
            retrieval_service.optimize_context(
                user_id=USER_ID,
                retrieved=partial,
            )
        )

        assert optimized_partial == partial

        assert (
            partial_metrics["consolidations_used"]
            == 0
        )

        check("Partial source retrieval fallback")

        # =============================================
        # 10. METADATA UPDATE
        # =============================================

        memory_service.update_memory(
            user_id=USER_ID,
            memory_id=source_ids[0],
            importance_score=0.9,
        )

        assert (
            get_consolidation(
                consolidation_id
            ).status == "ACTIVE"
        )

        check("Importance update preserves consolidation")

        # =============================================
        # 11. SOURCE CONTENT UPDATE
        # =============================================

        memory_service.update_memory(
            user_id=USER_ID,
            memory_id=source_ids[2],
            content=UPDATED,
        )

        invalidated = get_consolidation(
            consolidation_id
        )

        assert invalidated.status == "INVALIDATED"

        assert invalidated.invalidated_at is not None

        assert (
            invalidated.invalidation_reason
            == "SOURCE_KNOWLEDGE_CHANGED"
        )

        check("Automatic invalidation")

        # =============================================
        # 12. FALLBACK AFTER INVALIDATION
        # =============================================

        updated_originals = get_retrieved()

        fallback, fallback_metrics = (
            retrieval_service.optimize_context(
                user_id=USER_ID,
                retrieved=updated_originals,
            )
        )

        assert fallback == updated_originals

        assert len(fallback) == 3

        assert (
            fallback_metrics["consolidations_used"]
            == 0
        )

        check("Invalidated consolidation excluded")

        # =============================================
        # 13. RECONSOLIDATION
        # =============================================

        recreated = (
            consolidation_service
            .create_consolidation(
                user_id=USER_ID,
                source_ids=source_ids,
            )
        )

        assert recreated["success"], recreated

        assert recreated["action"] == "CREATE"

        new_id = recreated["consolidation_id"]

        assert new_id != consolidation_id

        assert recreated["content"] == (
            "I am learning Redis "
            "for caching and messaging."
        )

        check("Reconsolidation after source change")

        # =============================================
        # 14. CROSS-USER ISOLATION
        # =============================================

        other_user = (
            db.query(User)
            .filter(User.id != USER_ID)
            .first()
        )

        assert other_user is not None

        cross_user = (
            consolidation_service
            .create_consolidation(
                user_id=other_user.id,
                source_ids=source_ids,
            )
        )

        assert not cross_user["success"]

        assert cross_user["reason"] == (
            "SOURCE_NOT_FOUND_OR_NOT_OWNED"
        )

        check("Cross-user isolation")

        # =============================================
        # 15. SOURCE DELETION AND PURGING
        # =============================================

        deleted_id = source_ids[2]

        deleted = memory_service.delete_memory(
            user_id=USER_ID,
            memory_id=deleted_id,
        )

        assert deleted is True

        assert (
            memory_service.get_memory(
                user_id=USER_ID,
                memory_id=deleted_id,
            )
            is None
        )

        assert (
            get_consolidation(consolidation_id)
            is None
        )

        assert get_consolidation(new_id) is None

        assert get_sources(consolidation_id) == []

        assert get_sources(new_id) == []

        check("Source deletion and derived data purge")

        # =============================================
        # 16. POSTGRESQL / QDRANT CONSISTENCY
        # =============================================

        remaining = (
            memory_service.get_user_memories(
                user_id=USER_ID
            )
        )

        remaining_ids = {
            memory.id
            for memory in remaining
        }

        assert remaining_ids == set(
            source_ids[:2]
        )

        points = (
            memory_service.qdrant_service
            .client.retrieve(
                collection_name=(
                    memory_service.qdrant_service
                    .MEMORY_COLLECTION_NAME
                ),
                ids=source_ids,
                with_payload=True,
                with_vectors=False,
            )
        )

        assert {
            point.id
            for point in points
        } == remaining_ids

        memory_map = {
            memory.id: memory
            for memory in remaining
        }

        for point in points:

            payload = point.payload or {}

            assert payload["user_id"] == USER_ID

            assert (
                payload["content"]
                == memory_map[point.id].content
            )

            assert (
                payload["memory_type"]
                == memory_map[point.id].memory_type
            )

        check("PostgreSQL/Qdrant consistency")

        # =============================================
        # FINAL EVALUATION
        # =============================================

        print("\n=== EVALUATION SUMMARY ===\n")

        assert len(passed) == 16

        print(
            f"Scenarios passed: {len(passed)}/16"
        )

        print(
            "Information preservation: "
            f"{manifest['preservation_rate']}%"
        )

        print(
            "Unsupported information: "
            f"{manifest['unsupported_information_rate']}%"
        )

        print(
            "Original context records: "
            f"{metrics['original_count']}"
        )

        print(
            "Optimized context records: "
            f"{metrics['optimized_count']}"
        )

        print(
            "Original context words: "
            f"{metrics['original_word_count']}"
        )

        print(
            "Optimized context words: "
            f"{metrics['optimized_word_count']}"
        )

        print(
            "Word reduction: "
            f"{metrics['word_reduction_percentage']}%"
        )

        print(
            f"Remaining original memories: "
            f"{len(remaining)}"
        )

        print("\n=== LATENCY METRICS ===\n")

        for name, elapsed in timings.items():

            print(
                f"{name}: {elapsed:.3f} ms"
            )

        print(
            "\nALL CONSOLIDATION "
            "INTEGRATION TESTS PASSED"
        )

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()


if __name__ == "__main__":

    run()
