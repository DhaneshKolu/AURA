from app.workers.celery_app import celery_app
from app.workers.celery_app import celery_app
from app.database.session import SessionLocal

from app.models.document import Document, DocumentStatus
from app.models.document_chunk import DocumentChunk

from app.services.document_extractor import extract_text
from app.services.document_processor import (
    clean_text,
    chunk_text,
)

from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService   


@celery_app.task
def add_numbers(a: int, b: int) -> int:
    return a + b


@celery_app.task
def process_document(document_id: int) -> None:

    db = SessionLocal()

    embedding_service = EmbeddingService()
    qdrant_service = QdrantService()

    qdrant_service.create_collection()

    try:

        document = db.get(
            Document,
            document_id,
        )

        if document is None:
            return

        document.status = DocumentStatus.PROCESSING
        document.error_message = None

        db.commit()

        # 1. Extract
        raw_text = extract_text(
            document.file_path,
            document.file_type,
        )

        # 2. Clean
        cleaned_text = clean_text(raw_text)

        if not cleaned_text:
            raise ValueError(
                "No readable text found in document."
            )

        # 3. Chunk
        chunks = chunk_text(cleaned_text)

        if not chunks:
            raise ValueError(
                "Document produced no text chunks."
            )

        # Remove existing vectors if task is retried
        qdrant_service.delete_document_chunks(
            document.id
        )

        # Remove existing chunks if task is retried
        db.query(DocumentChunk).filter(
            DocumentChunk.document_id == document.id
        ).delete()

        # 4. Save chunks and generate embeddings
        for index, content in enumerate(chunks):

            chunk = DocumentChunk(
                document_id=document.id,
                chunk_index=index,
                content=content,
            )

            db.add(chunk)

            db.flush()

            embedding = embedding_service.embed_text(
                content
            )

            qdrant_service.upsert_chunk(
                chunk_id=chunk.id,
                embedding=embedding,
                payload={
                    "user_id": document.user_id,
                    "document_id": document.id,
                    "chunk_id": chunk.id,
                    "chunk_index": index,
                    "filename": document.filename,
                    "content": content,
                },
            )

        # 5. Mark completed
        document.status = DocumentStatus.COMPLETED

        db.commit()

    except Exception as exc:

        db.rollback()

        document = db.get(
            Document,
            document_id,
        )

        if document is not None:

            document.status = DocumentStatus.FAILED
            document.error_message = str(exc)

            db.commit()

        raise

    finally:
        db.close()