import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.agent.service import AgentService
from app.auth.dependencies import get_current_user
from app.chat.followup import local_turn
from app.chat.schemas import ChatRequest, ChatResponse, ChatSource
from app.chat.turns import replay, request_key, study_data
from app.core.profiler import logger, profile
from app.database.base import utc_now_naive
from app.database.session import get_db
from app.goals.conversation import goal_turn
from app.models.conversation import Conversation
from app.models.document import Document, DocumentStatus
from app.models.message import Message
from app.models.user import User
from app.services.memory_eligibility import MemoryEligibilityService
from app.services.personalization import opt_out
from app.workers.tasks import process_memory

router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
)

agent_service = AgentService()


def dispatch_memory(user_id, question):
    try:
        with profile("chat.memory_task_dispatch"):
            task = process_memory.delay(user_id=user_id, user_message=question)
        logger.info("[MEMORY] Task queued | task_id=%s", task.id)
    except Exception:
        logger.exception("[MEMORY] Failed to queue memory task")


def format_answer(data: dict) -> str:
    """Persist the same readable answer the chat and history views display."""
    if "quiz" in data:
        questions = []
        for index, item in enumerate(data["quiz"], 1):
            options = "".join(f"  {option}\n" for option in item["options"])
            questions.append(
                f"{index}. {item['question']}\n{options}"
                f"Answer: {item['correct_answer']}\n{item['explanation']}"
            )
        return "\n\n".join(questions)
    if "flashcards" in data:
        return "\n\n".join(
            f"{index}. {card['question']}\n{card['answer']}"
            for index, card in enumerate(data["flashcards"], 1)
        )
    return data.get("answer") or data.get("summary", "")


@router.post(
    "",
    response_model=ChatResponse,
)
async def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    request_start = time.perf_counter()

    # --------------------------------------------------
    # Normalize document ID
    # --------------------------------------------------

    user_id = current_user.id
    previous = replay(db, user_id, request)
    if previous:
        return previous
    document_id = request.document_id

    if document_id == 0:
        document_id = None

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
    if request.conversation_id is not None and conversation is None:
        raise HTTPException(404, "Conversation not found.")
    if conversation and "document_id" not in request.model_fields_set:
        document_id = conversation.document_id

    # --------------------------------------------------
    # Validate document ownership
    # --------------------------------------------------

    document = None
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

    with profile("chat.agent_execution"):
        agent_result = goal_turn(
            db, user_id, conversation, document_id, request.question
        )
        if agent_result is None:
            agent_result = await local_turn(
                db, conversation, document_id, request, user_id
            )
        if agent_result is None:
            if document and document.status == DocumentStatus.PROCESSING:
                # Let the same planner decide which free-text requests need vectors.
                first = agent_service.planner.plan(request.question).steps[0]
                if (
                    first.tool_name == "document_search"
                    and first.metadata.get("retrieval_mode") != "general"
                ):
                    raise HTTPException(
                        409,
                        "This file is still indexing. Try a summary, quiz or flashcards now, or retry your question when the file is ready.",
                    )
            agent_result = await agent_service.run(
                db=db,
                user_id=user_id,
                query=request.question,
                document_id=document_id,
                top_k=request.top_k,
            )

    final = agent_result["results"][-1]
    if not final.success:
        if final.tool_name in {"quiz", "flashcards", "summarize"} and not agent_result[
            "metadata"
        ].get("chunks"):
            answer = "No matching passages yet. Attach a readable file, wait for processing to finish or try a different topic."
        elif final.tool_name == "quiz":
            raise HTTPException(status_code=502, detail=final.error)
        else:
            raise HTTPException(
                status_code=502, detail=f"The {final.tool_name} tool failed."
            )
    else:
        answer = format_answer(final.data)
        if not answer.strip():
            raise HTTPException(
                status_code=502, detail="The agent returned an empty response."
            )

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
    # Commit the complete pair only after validation, including for new chats.
    try:
        if conversation is None:
            conversation = Conversation(user_id=user_id, title=request.question[:255])
            db.add(conversation)
            db.flush()
        goal_id = final.data.get("goal_id") if final.success else None
        if final.success and final.data.get("goal") is not None:
            goal = final.data["goal"]
            goal.conversation_id = conversation.id
            db.add(goal)
            db.flush()
            goal_id = goal.id
        conversation.document_id = document_id
        conversation.updated_at = utc_now_naive()
        # Build response
        # --------------------------------------------------

        with profile("chat.response_construction"):
            response = ChatResponse(
                goal_id=goal_id,
                flashcards=final.data.get("flashcards") if final.success else None,
                quiz=final.data.get("quiz") if final.success else None,
                conversation_id=conversation.id,
                answer=answer,
                steps=[
                    {
                        "tool": r.tool_name,
                        "method": r.metadata.get("method"),
                        "source_count": len(sources) if r is final and sources else None,
                        "duration_ms": round(r.execution_time_ms, 2),
                        "load_ms": r.metadata.get("load_ms"),
                        "prompt_ms": r.metadata.get("prompt_ms"),
                        "generation_ms": r.metadata.get("generation_ms"),
                        "selected": r.metadata.get("selected_count"),
                        "chars": r.metadata.get("context_chars"),
                        "budget": r.metadata.get("context_budget"),
                    }
                    for r in agent_result["results"]
                ],
                sources=[ChatSource(**source) for source in sources],
            )

        # --------------------------------------------------
        messages = [
            Message(
                conversation_id=conversation.id,
                role="user",
                content=request.question,
            ),
            Message(
                conversation_id=conversation.id,
                role="assistant",
                content=answer,
                request_key=request_key(user_id, request),
                study_data=study_data(response, request, document_id),
            ),
        ]
        db.add_all(messages)
        db.flush()
        response.message_id = messages[-1].id
        db.commit()
    except StaleDataError as exc:
        db.rollback()
        raise HTTPException(
            409, "This plan has changed. Refresh before trying again."
        ) from exc
    except IntegrityError:
        db.rollback()
        previous = replay(db, user_id, request)
        if previous:
            return previous
        raise

    # Memory eligibility evaluation
    # --------------------------------------------------

    with profile("chat.memory_eligibility"):
        should_process_memory = (
            final.tool_name
            not in {
                "study_plan",
                "goal_progress",
                "greeting",
                "name_recall",
                "review",
                "follow_up",
                "summarize",
                "quiz",
                "flashcards",
            }
            and not (metadata.get("personalize") or metadata.get("fact_field"))
            and not opt_out(request.question)
            and MemoryEligibilityService.should_process(request.question)
        )

    # --------------------------------------------------
    # Dispatch background memory processing
    # --------------------------------------------------

    if should_process_memory:
        # The reply is already committed. Broker reconnects must not hold the
        # greeting or acknowledgement open.
        background_tasks.add_task(dispatch_memory, user_id, request.question)
    else:
        logger.info("[MEMORY] Skipped by eligibility filter")
    # --------------------------------------------------
    # Total handler duration
    # --------------------------------------------------

    total_ms = (time.perf_counter() - request_start) * 1000

    logger.info(
        "[CHAT] total_handler_duration=%.2f ms",
        total_ms,
    )

    return response
