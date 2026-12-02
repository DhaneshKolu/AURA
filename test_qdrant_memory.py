from app.services.qdrant_service import QdrantService


def main():

    qdrant = QdrantService()

    # Make sure collection exists
    qdrant.create_memory_collection()

    # Fake embedding with the correct dimension
    embedding = [0.1] * 384

    print("Inserting test memory...")

    qdrant.upsert_memory(
        memory_id=1,
        user_id=2,
        content="I prefer Java for backend development.",
        memory_type="PREFERENCE",
        embedding=embedding,
    )

    print("Memory inserted successfully.")

    print("\nSearching memory...")

    results = qdrant.search_memories(
        query_vector=embedding,
        user_id=1,
        limit=5,
    )

    for result in results:
        print(result)


if __name__ == "__main__":
    main()