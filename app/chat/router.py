import re
import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.agent.schemas import ToolResult
from app.agent.service import AgentService
from app.auth.dependencies import get_current_user
from app.chat.followup import COMPARE, CONTINUATION, local_turn
from app.chat.general import (
    EVERYDAY,
    RELATED,
    SOURCE_REQUEST,
    general_turn,
    recent_dialogue,
    result,
)
from app.chat.reasoning import semantic_turn
from app.chat.schemas import ChatRequest, ChatResponse, ChatSource
from app.chat.turns import replay, request_key, study_data
from app.core.config import settings
from app.core.profiler import logger, profile
from app.database.base import utc_now_naive
from app.database.session import get_db
from app.goals.conversation import goal_turn
from app.models.conversation import Conversation
from app.models.document import Document, DocumentStatus
from app.models.message import Message
from app.models.user import User
from app.services.conversation_intents import FILE_NOUN, lesson_request, literal_topic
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


async def route_chat(db, user_id, conversation, document, request):
    """Resolve explicit scope first. Only ordinary questions can cross to general chat."""
    document_id = document.id if document is not None else None
    question = " ".join(request.question.split())
    if not question:
        raise HTTPException(422, "Enter a question first.")
    if request.mode == "general":
        return await general_turn(
            request.question, recent_dialogue(db, conversation, document_id)
        )

    goal = goal_turn(db, user_id, conversation, document_id, request.question)
    if goal is not None:
        return goal

    auto = request.mode == "auto"
    needs_source = bool(SOURCE_REQUEST.search(question)) or opt_out(question)
    plan = agent_service.planner.plan(request.question)
    ordinary = [s.tool_name for s in plan.steps] == ["document_search", "generate"]
    intent = plan.steps[-1].metadata.get("intent")
    beginner = intent == "beginner"
    lesson = (ordinary or intent == "overview") and lesson_request(question)
    # "Summarize it" after a general answer belongs to that discussion.
    implicit = intent and not FILE_NOUN.search(question)
    related = ordinary and (
        CONTINUATION.fullmatch(question)
        or COMPARE.fullmatch(question)
        or RELATED.match(question)
    )
    history = None
    if auto and not needs_source and conversation and (implicit or related or lesson):
        history = recent_dialogue(db, conversation, document_id)
        if history:
            return await general_turn(request.question, history)

    local = await local_turn(
        db, conversation, document_id, request, user_id, lesson=lesson
    )
    if local is not None:
        return local

    async def general(*, after_search=False):
        turns = (
            history
            if history is not None
            else recent_dialogue(db, conversation, document_id)
        )
        return await general_turn(request.question, turns, after_search=after_search)

    first = plan.steps[0]
    allow_general = auto and ordinary and not needs_source
    if allow_general and EVERYDAY.match(question):
        return await general()
    named_outline = bool(first.metadata.get("topic_query"))
    if not document and (ordinary or beginner or named_outline):
        start = time.perf_counter()
        has_files = db.scalar(
            select(Document.id).where(Document.user_id == user_id).limit(1)
        )
        if has_files is None:
            if allow_general or (named_outline and auto and not needs_source):
                return await general()
            if auto and not needs_source:
                return result(
                    "orientation",
                    "What would you like to learn? Tell me a topic, or attach a file and I’ll suggest where to start.",
                )
            empty = result(
                "generate",
                "Attach a readable file first so I can check it for you.",
                "local",
            )
            empty["results"].insert(
                0,
                ToolResult(
                    "document_search",
                    True,
                    data=[],
                    metadata={"method": "no_files"},
                    execution_time_ms=(time.perf_counter() - start) * 1000,
                ),
            )
            return empty

    if (
        document
        and document.status == DocumentStatus.PROCESSING
        and first.tool_name == "document_search"
        and first.metadata.get("retrieval_mode") != "general"
    ):
        raise HTTPException(
            409,
            "This file is still indexing. Try a summary, quiz or flashcards now, or retry your question when the file is ready.",
        )
    routing = None
    if ordinary and settings.SEMANTIC_ROUTING:
        answer, routing = await semantic_turn(
            db, user_id, conversation, document_id, request, plan
        )
        if answer is not None:
            answer["routing"] = routing
            return answer
        if routing and (
            routing.intent != "question"
            or (
                routing.candidate in {"follow", "compare"}
                and routing.via == "retrieval"
                and RELATED.match(question)
            )
        ):
            allow_general = False
    response = await agent_service.run(
        db=db,
        user_id=user_id,
        query=request.question,
        document_id=document_id,
        top_k=request.top_k,
        plan=plan,
    )
    response["routing"] = routing
    final = response["results"][-1]
    if allow_general and final.success and final.metadata.get("method") == "no_match":
        # Very short terms in a selected file are often ambiguous acronyms.
        topic = literal_topic(question)
        if document and topic and len(topic) <= 3:
            final.metadata["method"] = "ambiguous_term"
            return response
        # A miss on a fragment or unresolved reference does not supply a
        # subject for the general model. Keep the selected file in scope.
        if document and (
            not re.match(
                r"^(?:who|where|what|when|which|why|how|explain|define|is|are|do|does|can|could|tell)\b",
                question,
                re.I,
            )
            or re.search(
                r"\b(?:this|that|these|those|it|them|above|earlier|further|deeper|things|stuff|previous|mentioned)\b",
                question,
                re.I,
            )
        ):
            return response
        answer = await general(after_search=True)
        answer["routing"] = routing
        answer["results"] = response["results"][:-1] + answer["results"]
        return answer
    return response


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
        agent_result = await route_chat(db, user_id, conversation, document, request)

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
                mode=request.mode,
                routing=agent_result.get("routing"),
                processing_ms=round((time.perf_counter() - request_start) * 1000, 2),
                starter_topic=final.data.get("starter_topic")
                if final.success
                else None,
                goal_id=goal_id,
                flashcards=final.data.get("flashcards") if final.success else None,
                quiz=final.data.get("quiz") if final.success else None,
                conversation_id=conversation.id,
                answer=answer,
                steps=[
                    {
                        "tool": r.tool_name,
                        "method": r.metadata.get("method"),
                        "source_count": len(sources)
                        if r is final and sources
                        else None,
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
            request.mode != "general"
            and final.tool_name
            not in {
                "general_chat",
                "mode_hint",
                "orientation",
                "study_plan",
                "goal_progress",
                "greeting",
                "name_recall",
                "review",
                "follow_up",
                "explain",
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
