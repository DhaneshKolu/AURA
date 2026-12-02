from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService


class RetrievalService:
    """
    Service responsible for semantic retrieval of document chunks.
    """

    MIN_RELEVANCE_SCORE = 0.20

    def __init__(self):
        self.embedding_service = EmbeddingService()
        self.qdrant_service = QdrantService()

        # Make sure the collection exists.
        self.qdrant_service.create_collection()

    def search(
        self,
        db: Session,
        query: str,
        user_id: int,
        document_id: int | None = None,
        top_k: int = 5,
    ):
        """
        Retrieve semantically relevant document chunks
        belonging to the authenticated user.
        """

        # 1. Convert query into an embedding
        query_vector = self.embedding_service.embed_text(
            query
        )

        # 2. Search Qdrant
        qdrant_results = self.qdrant_service.search(
            query_vector=query_vector,
            limit=top_k,
            user_id=user_id,
            document_id=document_id,
        )

        results = []

        # 3. Process retrieved chunks
        for result in qdrant_results:

            # Ignore semantically weak matches
            if result.score < self.MIN_RELEVANCE_SCORE:
                continue

            chunk_id = result.payload.get("chunk_id")

            if chunk_id is None:
                continue

            # 4. Verify/retrieve data from PostgreSQL
            chunk = db.scalar(
                select(DocumentChunk)
                .join(Document)
                .where(
                    DocumentChunk.id == chunk_id,
                    Document.user_id == user_id,
                )
            )

            if chunk is None:
                continue

            results.append(
                {
                    "document_id": chunk.document_id,
                    "chunk_id": chunk.id,
                    "chunk_index": chunk.chunk_index,
                    "score": result.score,
                    "filename": chunk.document.filename,
                    "content": chunk.content,
                }
            )

        return results
    
    def get_all_user_chunks(
        self,
        db: Session,
        user_id: int,
        document_id: int | None = None,
        limit: int = 50,
    ):
        """
        Retrieve document chunks belonging to the authenticated user.

        Used when the user asks for a general operation over
        their uploaded documents instead of a specific semantic search.
        """

        query = (
            select(DocumentChunk)
            .join(Document)
            .where(
                Document.user_id == user_id,
            )
            .order_by(
                DocumentChunk.document_id,
                DocumentChunk.chunk_index,
            )
            .limit(limit)
        )

        if document_id is not None:
            query = query.where(
                DocumentChunk.document_id == document_id
            )

        chunks = db.scalars(query).all()

        results = []

        for chunk in chunks:
            results.append(
                {
                    "document_id": chunk.document_id,
                    "chunk_id": chunk.id,
                    "chunk_index": chunk.chunk_index,
                    "score": None,
                    "filename": chunk.document.filename,
                    "content": chunk.content,
                }
            )

        return results    