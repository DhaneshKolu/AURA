from app.database.session import SessionLocal
from app.services.memory_service import MemoryService


db = SessionLocal()

try:
    service = MemoryService(db)

    results = service.search_memories(
        user_id=1,
        query="Software Development Engineer",
        top_k=5,
        track_access=False,
        similarity_threshold=0.0,
    )

    print("Results:", len(results))

    for result in results:
        memory = result["memory"]

        print("--------------------------------")
        print("ID:", memory.id)
        print("Content:", memory.content)
        print("Type:", memory.memory_type)
        print("Score:", result["score"])

finally:
    db.close()