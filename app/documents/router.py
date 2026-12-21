import os
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.models.document import Document, DocumentStatus
from app.models.user import User
from app.models.document_chunk import DocumentChunk
from app.schemas.document import DocumentResponse
from app.services.document_validator import validate_document
from app.workers.tasks import process_document
from app.schemas.search import (
    SemanticSearchRequest,
    SemanticSearchResponse,
    SemanticSearchResult,
)
from app.services.retrieval_service import RetrievalService
from app.services.qdrant_service import QdrantService

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)

STORAGE_DIR = Path("storage/documents")

STORAGE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required.",
        )

    # Read uploaded file
    contents = await file.read()

    file_size = len(contents)

    # Validate
    try:
        extension = validate_document(
            file.filename,
            file_size,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    # Generate safe storage name
    stored_filename = f"{uuid.uuid4().hex}{extension}"

    file_path = STORAGE_DIR / stored_filename

    # Save physical file
    try:
        file_path.write_bytes(contents)

    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail="Could not save uploaded file.",
        ) from exc

    # Create database record
    document = Document(
        user_id=current_user.id,
        filename=file.filename,
        stored_filename=stored_filename,
        file_path=str(file_path),
        file_type=extension,
        file_size=file_size,
        status=DocumentStatus.PENDING,
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    # Queue background processing
    process_document.delay(document.id)

    return document


@router.post(
    "/search",
    response_model=SemanticSearchResponse,
)
def semantic_search(
    request: SemanticSearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    results = RetrievalService().search(
        db=db,
        query=request.query,
        user_id=current_user.id,
        document_id=request.document_id,
        top_k=request.top_k,
    )

    return SemanticSearchResponse(
        results=[SemanticSearchResult(**result) for result in results]
    )


@router.get(
    "",
    response_model=list[DocumentResponse],
)
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    documents = db.scalars(
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
    ).all()

    return documents


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    document.text_ready = document.status == DocumentStatus.COMPLETED or (
        document.status == DocumentStatus.PROCESSING
        and db.scalar(
            select(DocumentChunk.id)
            .where(DocumentChunk.document_id == document.id)
            .limit(1)
        )
        is not None
    )
    return document


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    # Delete the physical file when it still exists. A missing file should not
    # prevent cleanup of the database record and its vector chunks.
    if os.path.exists(document.file_path):
        try:
            os.remove(document.file_path)
        except OSError as exc:
            raise HTTPException(
                status_code=500,
                detail="Could not delete stored file.",
            ) from exc

    # Remove vectors before deleting the database record. Document chunks are
    # removed through the relationship cascade when the document is deleted.
    try:
        QdrantService().delete_document_chunks(document.id)
        db.delete(document)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not delete document.",
        ) from exc

    return None
