from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db

from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User

from app.chat.schemas import ChatRequest, ChatResponse, ChatSource

from app.agent.service import AgentService
from app.services.memory_extractor import MemoryExtractor
from app.services.memory_service import MemoryService


router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
)


agent_service = AgentService()


@router.post(
    "",
    response_model=ChatResponse,
)
async def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    # --------------------------------------------------
    # Find existing conversation
    # --------------------------------------------------

    if request.conversation_id is not None:

        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == request.conversation_id,
                Conversation.user_id == current_user.id,
            )
        )

    else:

        conversation = None


    # --------------------------------------------------
    # Create new conversation
    # --------------------------------------------------

    if conversation is None:

        conversation = Conversation(
            user_id=current_user.id,
            document_id=request.document_id,
            title=request.question[:255],
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)


    # --------------------------------------------------
    # Save user message
    # --------------------------------------------------

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=request.question,
    )

    db.add(user_message)
    db.commit()


    # --------------------------------------------------
    # Run Agent
    # --------------------------------------------------

    agent_result = await agent_service.run(
        db=db,
        user_id=current_user.id,
        query=request.question,
        document_id=request.document_id,
        top_k=request.top_k,
    )   


    answer_data = agent_result["metadata"].get(
        "answer",
        agent_result["metadata"].get("summary", ""),
    )

    if isinstance(answer_data, dict):
        answer = answer_data.get(
            "answer",
            answer_data.get("summary", ""),
        )
    else:
        answer = str(answer_data)

    # --------------------------------------------------
    # Extract sources
    # --------------------------------------------------

    metadata = agent_result.get(
        "metadata",
        {},
    )

    sources = metadata.get(
        "chunks",
        [],
    )


    # --------------------------------------------------
    # Save assistant message
    # --------------------------------------------------

    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
    )

    db.add(assistant_message)
    db.commit()


    # --------------------------------------------------
    # Memory extraction
    # --------------------------------------------------

    try:

        memory_extractor = MemoryExtractor()

        memory_candidates = memory_extractor.extract(
            user_message=request.question,
            assistant_message=answer,
        )

        memory_service = MemoryService(db)

        for candidate in memory_candidates:

            memory_service.create_memory(
                user_id=current_user.id,
                content=candidate["content"],
                memory_type=candidate["memory_type"],
                importance_score=candidate.get(
                    "importance_score",
                    0.5,
                ),
            )

    except Exception as exc:

        print(
            f"Memory extraction failed: {exc}"
        )


    # --------------------------------------------------
    # Response
    # --------------------------------------------------

    return ChatResponse(
        conversation_id=conversation.id,
        answer=answer,
        sources=[
            ChatSource(**source)
            for source in sources
        ],
    )