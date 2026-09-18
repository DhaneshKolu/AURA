from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from app.core.config import settings


class QdrantService:
    VECTOR_SIZE = 384

    def __init__(self):
        self.client = QdrantClient(url=settings.QDRANT_URL)
        self.collection_name = settings.QDRANT_COLLECTION_NAME

    def create_collection(self):
        """
        Create the Qdrant collection if it does not already exist.
        """
        collections = self.client.get_collections().collections

        exists = any(
            collection.name == self.collection_name
            for collection in collections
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
        Check whether the configured collection exists.
        """
        collections = self.client.get_collections().collections

        return any(
            collection.name == self.collection_name
            for collection in collections
        )

    def upsert_chunk(
        self,
        chunk_id: int,
        embedding: list[float],
        payload: dict,
    ):
        """
        Insert or update a document chunk vector in Qdrant.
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
    ):
        """
        Search Qdrant for the most semantically similar chunks.
        """

        query_filter = None

        if user_id is not None or document_id is not None:
            from qdrant_client.models import FieldCondition, Filter, MatchValue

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
            limit=limit,
        )

        return results.points
    
    def delete_document_chunks(self, document_id: int):
        """
        Delete all vectors belonging to a document.
        """

        from qdrant_client.models import FieldCondition, Filter, MatchValue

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