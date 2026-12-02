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

from app.services.memory_service import MemoryService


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

    return service.get_user_memories(
        user_id=current_user.id
    )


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

    service = MemoryService(db)

    results = service.search_memories(
        user_id=current_user.id,
        query=data.query,
        top_k=data.top_k,
        track_access=True,
    )

    return [
        {
            "id": item["memory"].id,
            "content": item["memory"].content,
            "memory_type": item["memory"].memory_type,
            "importance_score": (
                item["memory"].importance_score
            ),
            "access_count": (
                item["memory"].access_count
            ),
            "score": item["score"],
        }
        for item in results
    ]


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