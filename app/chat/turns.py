"""Replay completed turns and resolve explicit references within one study thread."""

import hashlib
import re

from fastapi import HTTPException
from sqlalchemy import select

from app.chat.schemas import ChatResponse
from app.models.conversation import Conversation
from app.models.message import Message
from app.services.retrieval_service import load_passages


def request_key(user_id, request):
    if request.request_id:
        return f"{user_id}:{request.request_id}"


def fingerprint(request):
    # Omitted scope inherits the conversation. Explicit null clears it.
    return hashlib.sha256(
        request.model_dump_json(exclude_unset=True).encode()
    ).hexdigest()


def study_data(response, request, document_id):
    data = response.model_dump(
        mode="json",
        exclude={"answer", "conversation_id", "sources", "message_id"},
        exclude_none=True,
    )
    data["refs"] = [[s.chunk_id, s.document_id, s.score] for s in response.sources]
    data["scope"] = document_id
    data["fingerprint"] = fingerprint(request)
    return data


def history(db, user_id, messages):
    # Never serialize internal retry keys or duplicate passage text in storage.
    ids = {ref[0] for m in messages for ref in (m.study_data or {}).get("refs", [])}
    passages = load_passages(db, user_id, ids, include_processing=True)
    for m in messages:
        data = m.study_data or {}
        yield {
            "id": m.id,
            "message_id": m.id,
            "mode": data.get("mode", "auto"),
            "routing": data.get("routing"),
            "processing_ms": data.get("processing_ms"),
            "starter_topic": data.get("starter_topic"),
            "goal_id": data.get("goal_id"),
            "attempt": data.get("attempt"),
            "conversation_id": m.conversation_id,
            "role": m.role,
            "scope": data.get("scope"),
            "content": m.content,
            "created_at": m.created_at,
            "quiz": data.get("quiz"),
            "flashcards": data.get("flashcards"),
            "steps": data.get("steps", []),
            "sources": [
                dict(passages[key], score=score)
                for key, doc, score in data.get("refs", [])
                if key in passages and passages[key]["document_id"] == doc
            ],
        }


def replay(db, user_id, request):
    key = request_key(user_id, request)
    if not key:
        return
    row = db.scalar(
        select(Message)
        .join(Conversation)
        .where(Conversation.user_id == user_id, Message.request_key == key)
    )
    if row:
        if row.study_data["fingerprint"] != fingerprint(request):
            raise HTTPException(
                409, "This request ID was already used for another question."
            )
        return ChatResponse(answer=row.content, **next(history(db, user_id, [row])))


REFERENCE = re.compile(
    r"(?:please )?(?:explain|show|review|what(?:'s| is) the answer to) "
    r"(?:quiz )?(question|q|flashcard|card)\s*#?\s*(\d{1,3})[.?!]*",
    re.IGNORECASE,
)


def review(db, conversation, document_id, question):
    match = REFERENCE.fullmatch(" ".join(question.split()))
    if not match:
        return None
    quiz = match[1].lower().startswith("q")
    kind = "quiz" if quiz else "flashcards"
    label = "question" if quiz else "card"
    index = int(match[2])
    if conversation:
        recent = db.scalars(
            select(Message.study_data)
            .where(
                Message.conversation_id == conversation.id, Message.role == "assistant"
            )
            .order_by(Message.id.desc())
            .limit(10)
        )
        for data in recent:
            if not data or data.get("scope") != document_id:
                break
            items = data.get(kind)
            if not items:
                continue
            if not 1 <= index <= len(items):
                return f"Choose a {label} from 1 to {len(items)}."
            item = items[index - 1]
            solution = (
                f"{item['correct_answer']}\n\n{item['explanation']}"
                if quiz
                else item["answer"]
            )
            return f"{label.title()} {index} · {item['question']}\n\nAnswer: {solution}"
    return f"I couldn't find a recent {label} in this chat for the selected files. Try Quiz me or Flashcards first."
