import re
from functools import cached_property

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.profiler import logger, profile
from app.models.document import Document, DocumentStatus
from app.models.document_chunk import DocumentChunk
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService
from app.services.passage_ranking import candidate_limit, rerank


class RetrievalService:
    """
    Service responsible for semantic retrieval
    of document chunks.
    """

    MIN_RELEVANCE_SCORE = 0.20

    @cached_property
    def embedding_service(self):
        return EmbeddingService()

    @cached_property
    def qdrant_service(self):
        service = QdrantService()
        service.create_collection()
        return service

    def search(
        self,
        db: Session,
        query: str,
        user_id: int,
        document_id: int | None = None,
        top_k: int = 5,
        *,
        query_vector: list[float] | None = None,
    ):
        """
        Retrieve semantically relevant document chunks
        belonging to the authenticated user.
        """

        with profile("retrieval.semantic_search_total"):
            # ------------------------------------------
            # 1. Convert query into embedding
            # ------------------------------------------

            if query_vector is None:
                with profile("retrieval.query_embedding"):
                    query_vector = self.embedding_service.embed_text(query)

            # ------------------------------------------
            # 2. Search Qdrant
            # ------------------------------------------

            with profile("retrieval.qdrant_search"):
                qdrant_results = self.qdrant_service.search(
                    query_vector=query_vector,
                    limit=candidate_limit(top_k),
                    ids_only=True,
                    user_id=user_id,
                    document_id=document_id,
                )

            # Reject weak hits before a single, ownership-scoped SQL lookup.
            scores = {}
            for hit in qdrant_results:
                chunk_id = (hit.payload or {}).get("chunk_id")
                if type(chunk_id) is int and hit.score >= self.MIN_RELEVANCE_SCORE:
                    scores.setdefault(chunk_id, hit.score)

            with profile("retrieval.postgres_lookup"):
                rows = load_passages(db, user_id, scores, document_id)
            results = [
                dict(rows[key], score=score)
                for key, score in scores.items()
                if key in rows
            ]

            results = rerank(query, results, top_k)
            logger.info(
                "[RETRIEVAL] mode=hybrid | top_k=%s | returned_chunks=%s",
                top_k,
                len(results),
            )

        return results

    def literal_passages(self, db, user_id, document_id, topic, top_k):
        """A second chance for a term in one selected file after a vector miss."""
        if not document_id:
            return []
        rows = db.execute(
            select(DocumentChunk, Document.filename)
            .join(Document)
            .where(
                Document.user_id == user_id,
                Document.id == document_id,
                Document.status == DocumentStatus.COMPLETED,
                DocumentChunk.content.icontains(topic, autoescape=True),
            )
            .order_by(DocumentChunk.chunk_index)
            .limit(2 * top_k)
        )
        pattern = re.compile(r"(?<!\w)" + re.escape(topic) + r"(?!\w)", re.I)
        return [
            {
                "document_id": row.document_id,
                "chunk_id": row.id,
                "chunk_index": row.chunk_index,
                "score": None,
                "filename": name,
                "content": row.content,
            }
            for row, name in rows
            if pattern.search(row.content)
        ][:top_k]

    # ==================================================
    # GENERAL DOCUMENT RETRIEVAL
    # ==================================================

    def get_all_user_chunks(
        self,
        db: Session,
        user_id: int,
        document_id: int | None = None,
        limit: int = 32,
    ):
        """Evenly sample ordered IDs first, fetching text only for chosen passages."""
        order = (DocumentChunk.document_id, DocumentChunk.chunk_index, DocumentChunk.id)
        ranked = (
            select(
                DocumentChunk.id,
                func.row_number().over(order_by=order).label("pos"),
                func.count().over().label("total"),
            )
            .join(Document)
            .where(
                Document.user_id == user_id,
                Document.status.in_(
                    [DocumentStatus.COMPLETED, DocumentStatus.PROCESSING]
                ),
            )
        )
        if document_id is not None:
            ranked = ranked.where(Document.id == document_id)
        ranks = ranked.subquery()
        # Include both endpoints. PostgreSQL and SQLite divide integral
        # operands with truncation. Keep the first ID in each new bucket.
        n = ranks.c.total - 1
        pos = ranks.c.pos - 1
        width = func.nullif(n, 0)
        slots = max(2, limit) - 1
        boundary = (pos * slots).op("/")(width) > ((pos - 1) * slots).op("/")(width)
        query = (
            select(DocumentChunk, Document.filename)
            .join(Document, DocumentChunk.document_id == Document.id)
            .join(ranks, DocumentChunk.id == ranks.c.id)
            .where((pos == 0) | boundary)
            .order_by(ranks.c.pos)
            .limit(limit)
        )
        return [
            {
                "document_id": row.document_id,
                "chunk_id": row.id,
                "chunk_index": row.chunk_index,
                "score": None,
                "filename": name,
                "content": row.content,
            }
            for row, name in db.execute(query)
        ]


def load_passages(db, user_id, ids, document_id=None, *, include_processing=False):
    """Resolve saved citations and vector hits against current owned documents."""
    if not ids:
        return {}
    statuses = [DocumentStatus.COMPLETED]
    if include_processing:
        statuses.append(DocumentStatus.PROCESSING)
    query = (
        select(DocumentChunk, Document.filename)
        .join(Document)
        .where(
            Document.user_id == user_id,
            Document.status.in_(statuses),
            DocumentChunk.id.in_(list(ids)),
        )
    )
    if document_id is not None:
        query = query.where(Document.id == document_id)
    return {
        row.id: {
            "document_id": row.document_id,
            "chunk_id": row.id,
            "chunk_index": row.chunk_index,
            "filename": name,
            "content": row.content,
        }
        for row, name in db.execute(query)
    }
