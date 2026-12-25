from qdrant_client import QdrantClient

from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    HasIdCondition,
)

from app.core.config import settings


class QdrantService:
    VECTOR_SIZE = 384

    # Separate collection for persistent user memories
    MEMORY_COLLECTION_NAME = "aura_memories"

    def __init__(self):
        self.client = QdrantClient(url=settings.QDRANT_URL)

        # Existing document collection
        self.collection_name = settings.QDRANT_COLLECTION_NAME

    # =========================================================
    # DOCUMENT COLLECTION
    # =========================================================

    def create_collection(self):
        """
        Create the document Qdrant collection if it
        does not already exist.
        """

        collections = self.client.get_collections().collections

        exists = any(
            collection.name == self.collection_name for collection in collections
        )

        if not exists:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.VECTOR_SIZE,
                    distance=Distance.COSINE,
                ),
            )

    def collection_exists(self) -> bool:
        """
        Check whether the configured document
        collection exists.
        """

        collections = self.client.get_collections().collections

        return any(
            collection.name == self.collection_name for collection in collections
        )

    # =========================================================
    # DOCUMENT CHUNKS
    # =========================================================

    def upsert_chunks(self, document, rows, vectors):
        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                PointStruct(
                    id=row.id,
                    vector=vector,
                    payload={
                        "user_id": document.user_id,
                        "document_id": document.id,
                        "chunk_id": row.id,
                        "chunk_index": row.chunk_index,
                        "filename": document.filename,
                        "content": row.content,
                    },
                )
                for row, vector in zip(rows, vectors, strict=True)
            ],
        )

    def upsert_chunk(
        self,
        chunk_id: int,
        embedding: list[float],
        payload: dict,
    ):
        """
        Insert or update a document chunk vector
        in Qdrant.
        """

        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                PointStruct(
                    id=chunk_id,
                    vector=embedding,
                    payload=payload,
                )
            ],
        )

    def search(
        self,
        query_vector: list[float],
        limit: int = 5,
        user_id: int | None = None,
        document_id: int | None = None,
        *,
        ids_only: bool = False,
    ):
        """
        Search Qdrant for semantically similar
        document chunks.

        Optional filters:
        - user_id
        - document_id
        """

        query_filter = None

        if user_id is not None or document_id is not None:
            conditions = []

            if user_id is not None:
                conditions.append(
                    FieldCondition(
                        key="user_id",
                        match=MatchValue(value=user_id),
                    )
                )

            if document_id is not None:
                conditions.append(
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )
                )

            query_filter = Filter(must=conditions)

        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=query_filter,
            with_payload=["chunk_id"] if ids_only else True,
            limit=limit,
        )

        return results.points

    def delete_document_chunks(
        self,
        document_id: int,
    ):
        """
        Delete all vectors belonging to a document.
        """

        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )
                ]
            ),
        )

    # =========================================================
    # MEMORY COLLECTION
    # =========================================================

    def create_memory_collection(self):
        """
        Create the dedicated memory collection.

        Document chunks and user memories are stored
        in separate Qdrant collections.
        """

        collections = self.client.get_collections().collections

        exists = any(
            collection.name == self.MEMORY_COLLECTION_NAME for collection in collections
        )

        if not exists:
            self.client.create_collection(
                collection_name=self.MEMORY_COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=self.VECTOR_SIZE,
                    distance=Distance.COSINE,
                ),
            )

    def memory_collection_exists(self) -> bool:
        """
        Check whether the memory collection exists.
        """

        collections = self.client.get_collections().collections

        return any(
            collection.name == self.MEMORY_COLLECTION_NAME for collection in collections
        )

    # =========================================================
    # MEMORY UPSERT
    # =========================================================

    def upsert_memory(
        self,
        memory_id: int,
        user_id: int,
        content: str,
        memory_type: str,
        embedding: list[float],
    ):
        """
        Insert or update a persistent user memory
        vector in Qdrant.
        """

        self.client.upsert(
            collection_name=self.MEMORY_COLLECTION_NAME,
            points=[
                PointStruct(
                    id=memory_id,
                    vector=embedding,
                    payload={
                        "memory_id": memory_id,
                        "user_id": user_id,
                        "content": content,
                        "memory_type": memory_type,
                    },
                )
            ],
        )

    # =========================================================
    # MEMORY SEARCH
    # =========================================================

    def search_memories(
        self,
        query_vector: list[float],
        user_id: int,
        limit: int = 5,
        allowed_memory_ids: list[int] | None = None,
    ):

        if limit <= 0:
            return []

        conditions = [
            FieldCondition(
                key="user_id",
                match=MatchValue(value=user_id),
            )
        ]

        # Restrict semantic search to memories
        # approved by PostgreSQL.

        if allowed_memory_ids is not None:
            if not allowed_memory_ids:
                return []

            conditions.append(HasIdCondition(has_id=allowed_memory_ids))

        query_filter = Filter(must=conditions)

        results = self.client.query_points(
            collection_name=self.MEMORY_COLLECTION_NAME,
            query=query_vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )

        memories = []

        for point in results.points:
            payload = point.payload or {}

            memories.append(
                {
                    "memory_id": point.id,
                    "user_id": payload.get("user_id"),
                    "content": payload.get("content"),
                    "memory_type": payload.get("memory_type"),
                    "score": point.score,
                }
            )

        return memories

    # =========================================================
    # MEMORY DELETE
    # =========================================================

    def delete_memory(
        self,
        memory_id: int,
    ):
        """
        Delete a memory vector from Qdrant.
        """

        self.client.delete(
            collection_name=self.MEMORY_COLLECTION_NAME,
            points_selector=[memory_id],
        )

    # =========================================================
    # MEMORY UPDATE
    # =========================================================

    def update_memory(
        self,
        memory_id: int,
        user_id: int,
        content: str,
        memory_type: str,
        embedding: list[float],
    ):
        """
        Update an existing memory vector.

        Qdrant upsert replaces the point with the
        same ID.
        """

        self.upsert_memory(
            memory_id=memory_id,
            user_id=user_id,
            content=content,
            memory_type=memory_type,
            embedding=embedding,
        )
