"""Derive a rolling owner profile from persisted activity. No extra personal data store."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from app.core.config import settings
from app.models import Conversation, Document, Memory, MemoryConsolidation, Message
from app.services.adaptive_memory import utc


def allocate(messages, avg_chars, created, accessed, confirmed, idle_days, query=""):
    # Saturating features prevent a single long message or a popular row dominating.
    pressure = sum(
        weight * min(1, max(0, value) / scale)
        for weight, value, scale in (
            (0.4, messages, 120),
            (0.1, avg_chars, 500),
            (0.2, created, 40),
            (0.2, accessed, 40),
            (0.1, confirmed, 20),
        )
    )
    pressure *= 2 ** (-max(0, idle_days - 7) / 30)
    complex_query = len(query.split()) >= 20 or any(
        w in query.casefold().split() for w in ("compare", "explain", "plan", "review")
    )
    demand = min(1, pressure + 0.2 * complex_query)
    return dict(
        capacity=100 + round(1400 * pressure),
        depth=3 + round(7 * demand),
        context_chars=min(settings.MEMORY_CONTEXT_CHARS, 720 + round(1800 * demand)),
        maintenance_hours=6 if pressure >= 0.65 else 24 if pressure >= 0.25 else 168,
        review_days=180 - round(60 * pressure),
        activity_score=round(pressure, 4),
    )


def profile(db, user_id, query="", now=None):
    now = now or datetime.now(timezone.utc)
    start = now - timedelta(days=30)
    days = (
        db.query(
            func.date(Message.created_at),
            func.count(),
            func.sum(func.length(Message.content)),
            func.max(Message.created_at),
        )
        .join(Conversation)
        .filter(
            Conversation.user_id == user_id,
            Message.role == "user",
            Message.created_at >= start.replace(tzinfo=None),
        )
        .group_by(func.date(Message.created_at))
        .all()
    )
    messages = sum(row[1] for row in days)
    avg = round(sum(row[2] for row in days) / max(1, messages))
    active, created, accessed, confirmed, last = (
        db.query(
            func.count(Memory.id).filter(Memory.status == "ACTIVE"),
            func.count(Memory.id).filter(Memory.created_at >= start),
            func.count(Memory.id).filter(Memory.last_accessed_at >= start),
            func.count(Memory.id).filter(
                Memory.last_confirmed_at >= start, Memory.confirmation_count > 1
            ),
            func.max(Memory.updated_at),
        )
        .filter(Memory.user_id == user_id)
        .one()
    )
    latest = max(
        [utc(row[3]) for row in days] + ([utc(last)] if last else []), default=start
    )
    idle = max(0, (now - latest).days)
    history = {str(row[0]): row[1] for row in days}
    return dict(
        messages=messages,
        average_chars=avg,
        active=active,
        created=created,
        accessed=accessed,
        confirmed=confirmed,
        idle_days=idle,
        daily=[
            dict(
                date=str(now.date() - timedelta(days=i)),
                count=history.get(str(now.date() - timedelta(days=i)), 0),
            )
            for i in reversed(range(14))
        ],
        **allocate(messages, avg, created, accessed, confirmed, idle, query),
    )


def workspace(db, user_id):
    stats = profile(db, user_id)
    docs = db.query(Document).filter_by(user_id=user_id)
    chats = db.query(Conversation).filter_by(user_id=user_id)
    return dict(
        **stats,
        adaptive=settings.MEMORY_ADAPTIVE_RANKING
        and settings.MEMORY_DYNAMIC_ALLOCATION,
        documents=docs.count(),
        conversations=chats.count(),
        summaries=db.query(MemoryConsolidation)
        .filter_by(user_id=user_id, status="ACTIVE")
        .count(),
        files=[
            dict(id=d.id, title=d.filename, status=d.status.value)
            for d in docs.order_by(Document.created_at.desc()).limit(6)
        ],
        recent=[
            dict(id=c.id, title=c.title, document_id=c.document_id)
            for c in chats.order_by(
                Conversation.updated_at.desc(), Conversation.id.desc()
            ).limit(6)
        ],
    )
