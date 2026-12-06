import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db

from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.models.document import Document

from app.chat.schemas import ChatRequest, ChatResponse, ChatSource

from app.agent.service import AgentService
from app.core.profiler import profile, logger

from app.workers.tasks import process_memory
from app.services.memory_eligibility import MemoryEligibilityService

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

    request_start = time.perf_counter()

    # --------------------------------------------------
    # Normalize document ID
    # --------------------------------------------------

    document_id = request.document_id

    if document_id == 0:
        document_id = None

    # --------------------------------------------------
    # Validate document ownership
    # --------------------------------------------------

    if document_id is not None:

        document = db.scalar(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == current_user.id,
            )
        )

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found",
            )

    # --------------------------------------------------
    # Find existing conversation
    # --------------------------------------------------

    with profile("chat.conversation_lookup"):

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

        with profile("chat.conversation_create"):

            conversation = Conversation(
                user_id=current_user.id,
                document_id=document_id,
                title=request.question[:255],
            )

            db.add(conversation)
            db.commit()
            db.refresh(conversation)

    # --------------------------------------------------
    # Save user message
    # --------------------------------------------------

    with profile("chat.save_user_message"):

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

    with profile("chat.agent_execution"):

        agent_result = await agent_service.run(
            db=db,
            user_id=current_user.id,
            query=request.question,
            document_id=document_id,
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

    with profile("chat.save_assistant_message"):

        assistant_message = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=answer,
        )

        db.add(assistant_message)
        db.commit()

    # --------------------------------------------------
    # Memory eligibility evaluation
    # --------------------------------------------------

    with profile("chat.memory_eligibility"):

        should_process_memory = (
            MemoryEligibilityService.should_process(
                request.question
            )
        )

    # --------------------------------------------------
    # Dispatch background memory processing
    # --------------------------------------------------

    if should_process_memory:

        try:

            with profile("chat.memory_task_dispatch"):

                memory_task = process_memory.delay(
                    user_id=current_user.id,
                    user_message=request.question,
                    assistant_message=answer,
                )

            logger.info(
                "[MEMORY] Task queued | task_id=%s",
                memory_task.id,
            )

        except Exception:

            logger.exception(
                "[MEMORY] Failed to queue memory task"
            )

    else:

        logger.info(
            "[MEMORY] Skipped by eligibility filter"
        )
    # --------------------------------------------------
    # Build response
    # --------------------------------------------------

    with profile("chat.response_construction"):

        response = ChatResponse(
            conversation_id=conversation.id,
            answer=answer,
            sources=[
                ChatSource(**source)
                for source in sources
            ],
        )

    # --------------------------------------------------
    # Total handler duration
    # --------------------------------------------------

    total_ms = (
        time.perf_counter() - request_start
    ) * 1000

    logger.info(
        "[CHAT] total_handler_duration=%.2f ms",
        total_ms,
    )

    return response