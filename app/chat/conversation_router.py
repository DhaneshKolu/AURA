from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User


router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)


# =========================================================
# GET ALL CONVERSATIONS
# =========================================================

@router.get("")
def get_conversations(
    document_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    query = select(Conversation).where(
        Conversation.user_id == current_user.id
    )

    if document_id is not None:
        query = query.where(
            Conversation.document_id == document_id
        )

    conversations = db.scalars(
        query.order_by(
            Conversation.updated_at.desc()
        )
    ).all()

    return conversations


# =========================================================
# GET ONE CONVERSATION
# =========================================================

@router.get("/{conversation_id}")
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    messages = db.scalars(
        select(Message)
        .where(
            Message.conversation_id == conversation.id
        )
        .order_by(
            Message.created_at.asc()
        )
    ).all()

    return {
        "id": conversation.id,
        "user_id": conversation.user_id,
        "document_id": conversation.document_id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": messages,
    }


# =========================================================
# DELETE ONE CONVERSATION
# =========================================================

@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    db.delete(conversation)
    db.commit()

    return None


# =========================================================
# DELETE ALL CONVERSATIONS
# =========================================================

@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_all_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    conversations = db.scalars(
        select(Conversation).where(
            Conversation.user_id == current_user.id
        )
    ).all()

    for conversation in conversations:
        db.delete(conversation)

    db.commit()

    return None