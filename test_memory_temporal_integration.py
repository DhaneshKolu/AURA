
import os
import time

from app.database.session import SessionLocal
from app.models.memory import Memory
from app.models.user import User
from app.services.memory_service import MemoryService


USER_ID = int(os.environ.get("TEMPORAL_TEST_USER_ID", "0"))

TEST_EMAIL = "memory.temporal@example.com"

JAVA = "I prefer Java for backend development."

NO_JAVA = "I no longer prefer Java for backend development."

REDIS = "I am currently learning Redis."

PROJECT = "I am building a project called Atlas."

COMPLETED = "I have completed a project called Atlas."


def run():

    db = SessionLocal()

    timings = []

    try:

        # =============================================
        # SAFETY CHECKS
        # =============================================

        user = db.query(User).filter(
            User.id == USER_ID,
            User.email == TEST_EMAIL,
        ).first()

        if USER_ID <= 0 or user is None:
            raise ValueError("Invalid temporal test account")

        existing_count = db.query(Memory).filter(
            Memory.user_id == USER_ID
        ).count()

        if existing_count:
            raise ValueError(
                "Test account must have no existing memories"
            )

        service = MemoryService(db)

        def store(label, content, memory_type):

            start = time.perf_counter()

            memory = service.create_memory(
                user_id=USER_ID,
                content=content,
                memory_type=memory_type,
            )

            elapsed = (
                time.perf_counter() - start
            ) * 1000

            timings.append(elapsed)

            print(
                f"{label}: "
                f"id={memory.id} | "
                f"status={memory.status} | "
                f"confirmations={memory.confirmation_count} | "
                f"duration={elapsed:.3f} ms"
            )

            return memory

        def get_memory(memory_id):

            memory = service.get_memory(
                user_id=USER_ID,
                memory_id=memory_id,
            )

            assert memory is not None

            db.refresh(memory)

            return memory

        def verify_supersession(old_id, new_id):

            old = get_memory(old_id)
            new = get_memory(new_id)

            assert old.status == "SUPERSEDED"
            assert old.superseded_by_id == new_id
            assert old.superseded_at is not None

            assert new.status == "ACTIVE"

        print("\n=== TEMPORAL MEMORY INTEGRATION ===\n")

        # =============================================
        # 1. INITIAL PREFERENCE
        # =============================================

        first = store(
            "1. Initial Java preference",
            JAVA,
            "PREFERENCE",
        )

        first_id = first.id

        assert first.status == "ACTIVE"
        assert first.confirmation_count == 1

        # =============================================
        # 2. IMMEDIATE CONFIRMATION
        # =============================================

        repeated = store(
            "2. Repeat Java preference",
            JAVA,
            "PREFERENCE",
        )

        assert repeated.id == first_id
        assert repeated.confirmation_count == 2

        # =============================================
        # 3. UNRELATED MEMORY
        # =============================================

        redis = store(
            "3. Learning Redis",
            REDIS,
            "SKILL",
        )

        redis_id = redis.id

        assert redis_id != first_id
        assert redis.status == "ACTIVE"

        # =============================================
        # 4. NON-ADJACENT CONFIRMATION
        # =============================================

        repeated = store(
            "4. Repeat Java after Redis",
            JAVA,
            "PREFERENCE",
        )

        assert repeated.id == first_id
        assert repeated.confirmation_count == 3

        # =============================================
        # 5. PREFERENCE REVERSAL
        # =============================================

        negative = store(
            "5. Java preference reversal",
            NO_JAVA,
            "PREFERENCE",
        )

        negative_id = negative.id

        assert negative_id != first_id

        verify_supersession(
            first_id,
            negative_id,
        )

        # =============================================
        # 6. PREFERENCE RESTORATION
        # =============================================

        restored = store(
            "6. Restore Java preference",
            JAVA,
            "PREFERENCE",
        )

        restored_id = restored.id

        assert restored_id not in {
            first_id,
            negative_id,
        }

        verify_supersession(
            negative_id,
            restored_id,
        )

        assert get_memory(first_id).status == "SUPERSEDED"

        # =============================================
        # 7. CONFIRM RESTORED PREFERENCE
        # =============================================

        repeated = store(
            "7. Confirm restored preference",
            JAVA,
            "PREFERENCE",
        )

        assert repeated.id == restored_id
        assert repeated.confirmation_count == 2

        # =============================================
        # 8. PROJECT CREATION
        # =============================================

        project = store(
            "8. Start project Atlas",
            PROJECT,
            "PROJECT",
        )

        project_id = project.id

        assert project.status == "ACTIVE"

        # =============================================
        # 9. PROJECT COMPLETION
        # =============================================

        completed = store(
            "9. Complete project Atlas",
            COMPLETED,
            "PROJECT",
        )

        completed_id = completed.id

        verify_supersession(
            project_id,
            completed_id,
        )

        # =============================================
        # 10. CATEGORY-BASED RETRIEVAL
        # =============================================

        preferences = service.get_user_memories_by_type(
            user_id=USER_ID,
            memory_type="PREFERENCE",
        )

        assert {
            memory.id for memory in preferences
        } == {restored_id}

        projects = service.get_user_memories_by_type(
            user_id=USER_ID,
            memory_type="PROJECT",
        )

        assert {
            memory.id for memory in projects
        } == {completed_id}

        print("10. Category retrieval: PASS")

        # =============================================
        # 11. SEMANTIC ACTIVE RETRIEVAL
        # =============================================

        active_results = service.search_memories(
            user_id=USER_ID,
            query=JAVA,
            top_k=1,
            track_access=False,
            similarity_threshold=0.90,
        )

        active_ids = {
            result["memory"].id
            for result in active_results
        }

        assert active_ids == {restored_id}

        assert all(
            result["memory"].status == "ACTIVE"
            for result in active_results
        )

        print("11. Semantic active retrieval: PASS")

        # =============================================
        # 12. HISTORICAL RETRIEVAL
        # =============================================

        historical = service.get_user_memories_by_type(
            user_id=USER_ID,
            memory_type="PREFERENCE",
            active_only=False,
        )

        assert {
            memory.id for memory in historical
        } == {
            first_id,
            negative_id,
            restored_id,
        }

        historical_results = service.search_memories(
            user_id=USER_ID,
            query=JAVA,
            top_k=20,
            track_access=False,
            similarity_threshold=-1.0,
            active_only=False,
        )

        historical_ids = {
            result["memory"].id
            for result in historical_results
        }

        expected_ids = {
            first_id,
            negative_id,
            restored_id,
            redis_id,
            project_id,
            completed_id,
        }

        assert historical_ids == expected_ids

        print("12. Historical retrieval: PASS")

        # =============================================
        # 13. POSTGRESQL / QDRANT CONSISTENCY
        # =============================================

        all_memories = service.get_user_memories(
            user_id=USER_ID
        )

        assert len(all_memories) == 6

        points = service.qdrant_service.client.retrieve(
            collection_name=(
                service.qdrant_service.MEMORY_COLLECTION_NAME
            ),
            ids=list(expected_ids),
            with_payload=True,
            with_vectors=False,
        )

        assert {
            point.id for point in points
        } == expected_ids

        memory_map = {
            memory.id: memory
            for memory in all_memories
        }

        for point in points:

            payload = point.payload or {}

            memory = memory_map[point.id]

            assert payload["user_id"] == USER_ID
            assert payload["memory_id"] == memory.id
            assert payload["content"] == memory.content
            assert payload["memory_type"] == memory.memory_type

        print("13. PostgreSQL/Qdrant consistency: PASS")

        # =============================================
        # 14. CROSS-USER RETRIEVAL
        # =============================================

        other_user = db.query(User).filter(
            User.id != USER_ID
        ).first()

        assert other_user is not None, (
            "Another account is required"
        )

        assert service.get_memory(
            user_id=other_user.id,
            memory_id=restored_id,
        ) is None

        query_vector = (
            service.embedding_service.generate_embedding(JAVA)
        )

        cross_user_results = (
            service.qdrant_service.search_memories(
                query_vector=query_vector,
                user_id=other_user.id,
                limit=20,
                allowed_memory_ids=list(expected_ids),
            )
        )

        assert cross_user_results == []

        print("14. Cross-user retrieval: PASS")

        # =============================================
        # FINAL DATABASE STATE
        # =============================================

        print("\n=== FINAL MEMORY STATE ===\n")

        all_memories = sorted(
            all_memories,
            key=lambda memory: memory.id,
        )

        for memory in all_memories:

            print(
                f"ID={memory.id} | "
                f"TYPE={memory.memory_type} | "
                f"STATUS={memory.status} | "
                f"CONFIRMATIONS={memory.confirmation_count} | "
                f"SUPERSEDED_BY={memory.superseded_by_id} | "
                f"CONTENT={memory.content}"
            )

        active_count = sum(
            memory.status == "ACTIVE"
            for memory in all_memories
        )

        superseded_count = sum(
            memory.status == "SUPERSEDED"
            for memory in all_memories
        )

        assert active_count == 3
        assert superseded_count == 3

        assert get_memory(first_id).confirmation_count == 3
        assert get_memory(restored_id).confirmation_count == 2

        print("\n=== EVALUATION SUMMARY ===\n")

        print("Scenarios passed: 14/14")
        print("Total records: 6")
        print(f"Active records: {active_count}")
        print(f"Superseded records: {superseded_count}")

        print(
            f"Average storage latency: "
            f"{sum(timings) / len(timings):.3f} ms"
        )

        print(
            f"Total storage latency: "
            f"{sum(timings):.3f} ms"
        )

        print("\nALL INTEGRATION TESTS PASSED")

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()


if __name__ == "__main__":

    run()
