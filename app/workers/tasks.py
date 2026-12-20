from app.workers.celery_app import celery_app
from app.core.config import settings
from app.services.memory_maintenance import consolidate_anchor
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
from app.services.memory_extractor import MemoryExtractor
from app.services.memory_service import MemoryService
from app.core.profiler import profile, logger


@celery_app.task
def add_numbers(a: int, b: int) -> int:
    return a + b


@celery_app.task
def process_document(document_id: int) -> None:

    db = SessionLocal()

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

        embedding_service = EmbeddingService()
        qdrant_service = QdrantService()
        qdrant_service.create_collection()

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

@celery_app.task(name="app.workers.tasks.process_memory")
def process_memory(
    user_id: int,
    user_message: str,
    assistant_message: str | None = None,
) -> dict:

    db = SessionLocal()

    try:

        logger.info(
            "[MEMORY TASK] Started | user_id=%s",
            user_id,
        )

        with profile("worker.memory_extraction"):

            memory_extractor = MemoryExtractor()

            extracted_memory = memory_extractor.extract(
                user_message=user_message,
            )

        if (
            not isinstance(extracted_memory, dict)
            or extracted_memory.get("should_store") is not True
        ):

            logger.info(
                "[MEMORY TASK] No eligible memory"
            )

            return {
                "status": "skipped",
                "user_id": user_id,
            }

        with profile("worker.memory_service_init"):

            memory_service = MemoryService(db)

        with profile("worker.memory_storage"):

            memory = memory_service.create_from_extraction(
                user_id=user_id,
                extracted_memory=extracted_memory,
            )

        schedule_consolidation(memory)

        logger.info(
            "[MEMORY TASK] Storage completed | user_id=%s",
            user_id,
        )

        return {
            "status": "completed",
            "user_id": user_id,
        }

    except Exception:

        db.rollback()

        logger.exception(
            "[MEMORY TASK] Processing failed"
        )

        raise

    finally:

        db.close()


@celery_app.task(name="app.workers.tasks.consolidate_memory", ignore_result=True)
def consolidate_memory(user_id: int, memory_id: int):
    if not settings.MEMORY_AUTO_CONSOLIDATE:
        return "DISABLED"
    with SessionLocal() as db:
        return consolidate_anchor(db, user_id, memory_id)


def schedule_consolidation(memory):
    """Optional work after a successful commit must never retry the write."""
    if not settings.MEMORY_AUTO_CONSOLIDATE or memory is None:
        return
    try:
        if memory.status == "ACTIVE" and memory.memory_type == "SKILL":
            consolidate_memory.apply_async(args=(memory.user_id, memory.id), retry=False)
    except Exception:
        logger.exception("[CONSOLIDATION] Failed to queue optional maintenance")


@celery_app.task(name="app.workers.tasks.review_skills", ignore_result=True)
def review_skills():
    """Periodic catch-up for missed skill events. Stagger users by owner ID."""
    from datetime import datetime, timezone
    from app.models import Memory
    from app.services.memory_allocation import profile

    if not settings.MEMORY_AUTO_CONSOLIDATE or not settings.MEMORY_DYNAMIC_ALLOCATION:
        return
    slot = int(datetime.now(timezone.utc).timestamp() // 21600)
    with SessionLocal() as db:
        skills = db.query(Memory).filter_by(status="ACTIVE",memory_type="SKILL")
        owners = skills.with_entities(Memory.user_id).distinct().all()
        for (owner,) in owners:
            slots = profile(db,owner)["maintenance_hours"] // 6
            if (slot + owner) % slots:
                continue
            rows = skills.filter_by(user_id=owner).order_by(Memory.id)
            count = rows.count()
            if count:
                offset = (slot // slots) % count
                schedule_consolidation(rows.offset(offset).first())
