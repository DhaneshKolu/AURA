from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.services.knowledge_evolution import review_peers
from app.services.memory_consolidation_invalidation_service import (
    MemoryConsolidationInvalidationService,
)

from app.auth.dependencies import get_current_user
from app.database.session import get_db

from app.memory.schemas import (
    MemoryCreate,
    MemoryUpdate,
    MemoryResponse,
    MemorySearchRequest,
    MemorySearchResponse,
)

from app.services.memory_allocation import workspace, profile
from app.core.config import settings
from app.services.memory_service import MemoryService
from app.services.memory_recall import MemoryRecall
from app.services.memory_maintenance import InvalidTransition, change_archive
from app.workers.tasks import schedule_consolidation


router = APIRouter(
    prefix="/memories",
    tags=["Memory"],
)


# =========================================================
# CREATE MEMORY
# =========================================================


@router.post(
    "",
    response_model=MemoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_memory(
    data: MemoryCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    service = MemoryService(db)

    memory = service.create_memory(
        user_id=current_user.id,
        content=data.content,
        memory_type=data.memory_type,
        importance_score=data.importance_score,
    )

    schedule_consolidation(memory)
    return memory


# =========================================================
# GET ALL MEMORIES
# =========================================================


@router.get(
    "",
    response_model=list[MemoryResponse],
)
def get_memories(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    service = MemoryService(db)

    days = (
        profile(db, current_user.id)["review_days"]
        if settings.MEMORY_DYNAMIC_ALLOCATION
        else 180
    )
    rows = service.get_user_memories(user_id=current_user.id)
    active = [row for row in rows if row.status == "ACTIVE"]
    for row in rows:
        row.review_days = days
        if row.status == "CONFLICTED":
            row.review_ids = [peer.id for peer in review_peers(row, active)]
    return rows


class Decision(BaseModel):
    choice: Literal["replace", "keep"]
    reviewed: dict[int, str]


@router.post("/{memory_id}/resolve", response_model=MemoryResponse)
def resolve_change(
    memory_id: int,
    data: Decision,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    owner = current_user.id
    service = MemoryService(db)
    row = service.get_locked_memory(owner, memory_id)
    if not row:
        raise HTTPException(404, "Memory not found.")
    if row.status != "CONFLICTED":
        raise HTTPException(409, "This change has already been reviewed.")
    peers = review_peers(
        row, service.get_active_memories(owner, row.memory_type, lock=True)
    )
    if data.reviewed != {m.id: m.content for m in [row, *peers]}:
        raise HTTPException(409, "These memories changed. Refresh and review again.")
    if data.choice == "keep":
        row.status = "ARCHIVED"
    else:
        if not peers or any(m.id > row.id for m in peers):
            raise HTTPException(
                409, "A newer or unsupported change needs manual review."
            )
        for peer in peers:
            peer.status = "SUPERSEDED"
            peer.superseded_at = datetime.now(timezone.utc)
            peer.superseded_by_id = row.id
        MemoryConsolidationInvalidationService(db).invalidate_by_sources(
            user_id=owner,
            source_memory_ids=[m.id for m in peers],
            reason="SOURCE_SUPERSEDED",
        )
        row.status = "ACTIVE"
    db.commit()
    return row


@router.get("/workspace")
def overview(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return workspace(db, current_user.id)


# =========================================================
# SEARCH MEMORIES
# =========================================================


@router.post(
    "/search",
    response_model=list[MemorySearchResponse],
)
def search_memories(
    data: MemorySearchRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    rows, _ = MemoryRecall(db).recall(current_user.id, data.query, data.top_k)
    return rows


def _change_archive(db, user_id, memory_id, archive):
    try:
        memory = change_archive(db, user_id, memory_id, archive=archive)
    except InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if memory is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    if not archive:
        schedule_consolidation(memory)
    return memory


@router.post("/{memory_id}/archive", response_model=MemoryResponse)
def archive_memory(
    memory_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return _change_archive(db, current_user.id, memory_id, True)


@router.post("/{memory_id}/restore", response_model=MemoryResponse)
def restore_memory(
    memory_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return _change_archive(db, current_user.id, memory_id, False)


# =========================================================
# GET ONE MEMORY
# =========================================================


@router.get(
    "/{memory_id}",
    response_model=MemoryResponse,
)
def get_memory(
    memory_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    service = MemoryService(db)

    memory = service.get_memory(
        user_id=current_user.id,
        memory_id=memory_id,
    )

    if memory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found",
        )

    return memory


# =========================================================
# UPDATE MEMORY
# =========================================================


@router.put(
    "/{memory_id}",
    response_model=MemoryResponse,
)
def update_memory(
    memory_id: int,
    data: MemoryUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    service = MemoryService(db)

    memory = service.update_memory(
        user_id=current_user.id,
        memory_id=memory_id,
        content=data.content,
        memory_type=data.memory_type,
        importance_score=data.importance_score,
    )

    if memory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found",
        )

    schedule_consolidation(memory)
    return memory


# =========================================================
# DELETE MEMORY
# =========================================================


@router.delete(
    "/{memory_id}",
)
def delete_memory(
    memory_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    service = MemoryService(db)

    deleted = service.delete_memory(
        user_id=current_user.id,
        memory_id=memory_id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found",
        )

    return {
        "message": "Memory deleted successfully",
        "memory_id": memory_id,
    }
