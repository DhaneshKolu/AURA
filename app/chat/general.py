"""General chat is separate from file evidence, saved memories and study actions."""

import asyncio
import re
from time import perf_counter

from fastapi import HTTPException
from sqlalchemy import select

from app.agent.schemas import ToolResult
from app.models.message import Message
from app.services.conversation_intents import (
    FILE,
    FILE_NOUN,
    document_intent,
    introduction,
    lesson_request,
    small_talk,
)
from app.services.llm_service import LLMService
from app.services.memory_intent import MemoryIntentService

# A selected file is context, not an instruction to use it for every turn.
# Explicit evidence requests must never fall back to an unsourced model answer.
SOURCE_REQUEST = re.compile(
    rf"\b(?:(?:in|from|using|according to|based on|refer to|about|use|read|check|search|consult|open|summari[sz]e) {FILE}"
    r"|(?:this|that|these|those|my|our|the|attached|selected|uploaded|provided|your) "
    r"(?:(?:uploaded|attached|selected|provided|course|lecture|revision|study|class) )?"
    r"(?:pdfs?|docs?|documents?|files?|notes?|slides?|materials?|papers?|text|passages?|attachments?|sources?|author|chapter|article|book|report)"
    r"|(?:pdfs?|documents?|files?|notes?|slides?|passages?|sources?) (?:only|say|says|mention|mentions|cover|covers)"
    r"|(?:page|chapter|section|passage|slide) (?:number )?\d+|what (?:i|we) uploaded"
    r"|(?:does|did) it (?:say|mention|cover|explain|include|discuss)|cite|citations?|uploaded|attached)\b"
    r"|\.(?:pdf|docx|txt|md)\b",
    re.IGNORECASE,
)
EVERYDAY = re.compile(
    r"^(?:(?:hi|hey|hello)[,! ]+)?(?:(?:can|could|would|will) (?:you|u) )?(?:please )?"
    r"(?:(?:(?:can|could) we )?(?:just )?(?:chat|talk)(?: with me)?|let['’]?s (?:chat|talk)|"
    r"how (?:are you|is your day)|who are you|what can you do|tell me (?:a|an) (?:joke|story)|"
    r"i(?:['’]m| am| feel) (?:bored|sad|happy|tired|stressed|anxious|overwhelmed)|"
    r"(?:help me )?(?:write|draft|compose|brainstorm|translate|rewrite|debug|suggest|recommend|plan a trip)|"
    r"(?:give|show) me (?:a |some )?(?:code|ideas|tips|advice|a recipe)|"
    r"(?:explain|teach me) .{1,90} (?:from scratch|from the basics|like i['’]?m (?:5|five|a beginner))|"
    r"(?:what (?:is|are)|how (?:do|can) i) (?:a pdf|a file|create a pdf)|"
    r"(?:what (?:is|are) |calculate |solve )?\d+\s*[+×*/-]\s*\d+)\b",
    re.IGNORECASE,
)
RELATED = re.compile(
    r"^(?:and |but |then |so |what about |how about |what if |why\b|"
    r"(?:(?:can|could) (?:you|u) )?(?:give|show) (?:me )?(?:one|another|an?) (?:more )?example|"
    r".{0,60}\b(?:it|that|this|them|those|they|its|their|the previous answer)\b)",
    re.IGNORECASE,
)


def result(tool, text, method="local", duration=0, usage=None):
    return {
        "results": [
            ToolResult(
                tool,
                True,
                data={"answer": text},
                metadata={"method": method, **(usage or {})},
                execution_time_ms=duration,
            )
        ],
        "metadata": {"chunks": []},
    }


def recent_dialogue(db, conversation, document_id):
    """Only consecutive general turns in the already authorized thread and scope."""
    if conversation is None:
        return []
    rows = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.id.desc())
        .limit(6)
    ).all()
    pairs = []
    for reply, question in zip(rows[::2], rows[1::2]):
        data = reply.study_data or {}
        steps = data.get("steps") or []
        if (
            reply.role != "assistant"
            or question.role != "user"
            or data.get("scope") != document_id
            or data.get("refs")
            or not steps
            or steps[-1].get("tool") != "general_chat"
        ):
            break
        # Older clients sent topic-free requests to general chat after an
        # empty search. Never revive the resulting guesses as context.
        if steps[-1].get("method") == "general_after_search" and lesson_request(
            question.content
        ):
            break
        pairs.append(f"User: {question.content[:240]}\nAURA: {reply.content[:480]}")
    return list(reversed(pairs))


async def general_turn(question, history, *, after_search=False):
    start = perf_counter()
    if greeting := small_talk(question):
        return result("greeting", greeting)
    if name := introduction(question):
        return result("greeting", f"Hi {name}! What would you like to work on today?")
    normalized = " ".join(question.split())
    needs_file = SOURCE_REQUEST.search(normalized) or (
        document_intent(normalized) in {"overview", "summary"}
        and (not history or FILE_NOUN.search(normalized))
    )
    if (
        needs_file
        or MemoryIntentService.category(normalized)
        or re.fullmatch(
            r"(?:what(?:'s| is) my (?:name|job)|where do i live|do you remember my name)[.!?]*",
            normalized,
            re.IGNORECASE,
        )
    ):
        return result(
            "mode_hint",
            "General chat skips files and saved memories. Switch to Auto to use them.",
        )
    if not history and lesson_request(normalized):
        return result(
            "orientation",
            "Which topic would you like me to explain? You can also choose Auto and select a file.",
        )
    if len(question) > 8000:
        raise HTTPException(
            422, "Please split this message into parts under 8,000 characters."
        )
    prompt = (
        "You are AURA. Have a natural conversation. Answer the latest question directly. "
        "Explain the requested subject simply and give a relevant example when useful. "
        "Ask one short clarifying question if the topic is unclear. "
        "Use general knowledge and this conversation only. You cannot access files, "
        "saved memories or live data. Never invent citations or claim to have taken actions. "
        "Be concise and honest about uncertainty.\n"
        + "".join(pair + "\n" for pair in history)
        + f"User: {question}\nAURA:"
    )
    model = LLMService()
    try:
        text = await asyncio.to_thread(
            model.generate, prompt, max_tokens=320, timeout=90
        )
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Empty answer")
    except (TimeoutError, RuntimeError, ValueError, OSError) as exc:
        raise HTTPException(
            503,
            "General chat couldn’t get a reply from Ollama. Check that Ollama and the configured model are available, then retry.",
        ) from exc
    return result(
        "general_chat",
        text.strip(),
        "general_after_search" if after_search else "general",
        (perf_counter() - start) * 1000,
        model.last_usage,
    )
