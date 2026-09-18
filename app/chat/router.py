from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.chat.schemas import (
    ChatRequest,
    ChatResponse,
    ChatSource,
)
from app.database.session import get_db
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.services.rag_service import RAGService


router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
)

rag_service = RAGService()


@router.post(
    "",
    response_model=ChatResponse,
)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Get existing conversation or create a new one
    if request.conversation_id is not None:

        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == request.conversation_id,
                Conversation.user_id == current_user.id,
            )
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

    else:

        conversation = Conversation(
            user_id=current_user.id,
            title=request.question[:255],
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    # 2. Store the user's message
    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=request.question,
    )

    db.add(user_message)
    db.commit()

    # 3. Run RAG
    try:

        result = rag_service.answer(
            db=db,
            question=request.question,
            user_id=current_user.id,
            document_id=request.document_id,
            top_k=request.top_k,
        )

    except RuntimeError as exc:

        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    # 4. Store assistant response
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=result["answer"],
    )

    db.add(assistant_message)
    db.commit()

    # 5. Return response
    return ChatResponse(
        conversation_id=conversation.id,
        answer=result["answer"],
        sources=[
            ChatSource(**source)
            for source in result["sources"]
        ],
    )