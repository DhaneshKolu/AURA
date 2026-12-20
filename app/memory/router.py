from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from sqlalchemy.orm import Session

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
    for row in rows:
        row.review_days = days
    return rows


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
