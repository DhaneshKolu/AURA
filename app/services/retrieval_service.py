
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_chunk import DocumentChunk

from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService

from app.core.profiler import profile, logger


class RetrievalService:
    """
    Service responsible for semantic retrieval
    of document chunks.
    """

    MIN_RELEVANCE_SCORE = 0.20

    def __init__(self):

        # Initialize embedding service
        with profile("retrieval.embedding_service_init"):

            self.embedding_service = EmbeddingService()

        # Initialize Qdrant service
        with profile("retrieval.qdrant_service_init"):

            self.qdrant_service = QdrantService()

        # Make sure the collection exists
        with profile("retrieval.collection_init"):

            self.qdrant_service.create_collection()

    # ==================================================
    # SEMANTIC DOCUMENT SEARCH
    # ==================================================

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

        with profile("retrieval.semantic_search_total"):

            # ------------------------------------------
            # 1. Convert query into embedding
            # ------------------------------------------

            with profile("retrieval.query_embedding"):

                query_vector = (
                    self.embedding_service.embed_text(
                        query
                    )
                )

            # ------------------------------------------
            # 2. Search Qdrant
            # ------------------------------------------

            with profile("retrieval.qdrant_search"):

                qdrant_results = (
                    self.qdrant_service.search(
                        query_vector=query_vector,
                        limit=top_k,
                        user_id=user_id,
                        document_id=document_id,
                    )
                )

            results = []

            # ------------------------------------------
            # 3. Process retrieved chunks
            # ------------------------------------------

            with profile("retrieval.process_results"):

                for result in qdrant_results:

                    # Ignore semantically weak matches
                    if result.score < self.MIN_RELEVANCE_SCORE:
                        continue

                    chunk_id = result.payload.get(
                        "chunk_id"
                    )

                    if chunk_id is None:
                        continue

                    # ----------------------------------
                    # 4. Retrieve from PostgreSQL
                    # ----------------------------------

                    with profile("retrieval.postgres_lookup"):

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

                    # ----------------------------------
                    # 5. Construct retrieval result
                    # ----------------------------------

                    with profile("retrieval.result_construction"):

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

            logger.info(
                "[RETRIEVAL] mode=semantic | "
                "top_k=%s | returned_chunks=%s",
                top_k,
                len(results),
            )

        return results

    # ==================================================
    # GENERAL DOCUMENT RETRIEVAL
    # ==================================================

    def get_all_user_chunks(
        self,
        db: Session,
        user_id: int,
        document_id: int | None = None,
        limit: int = 50,
    ):
        """
        Retrieve document chunks belonging to
        the authenticated user.

        Used for general document operations
        such as summarization, quizzes and flashcards.
        """

        with profile("retrieval.general_search_total"):

            # ------------------------------------------
            # 1. Build PostgreSQL query
            # ------------------------------------------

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

            # ------------------------------------------
            # 2. Execute query
            # ------------------------------------------

            with profile("retrieval.general_postgres_lookup"):

                chunks = db.scalars(query).all()

            results = []

            # ------------------------------------------
            # 3. Construct results
            # ------------------------------------------

            with profile("retrieval.general_result_construction"):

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

            logger.info(
                "[RETRIEVAL] mode=general | "
                "limit=%s | returned_chunks=%s",
                limit,
                len(results),
            )

        return results
