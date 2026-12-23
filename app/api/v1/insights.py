"""Aggregate only the signed-in student's activity. Never return personal content."""

from collections import defaultdict
from math import ceil, isfinite
from statistics import median

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.auth.dependencies import get_current_user
from app.core.config import settings
from app.database.session import get_db
from app.models import Conversation, Memory, MemoryConsolidation, Message, StudyGoal
from app.services.memory_allocation import profile

router = APIRouter(tags=["Insights"])
LIMIT = 100


def timing(values):
    ordered = sorted(values)
    return {
        "calls": len(values),
        "median_ms": round(median(values), 2),
        "p95_ms": ordered[ceil(0.95 * len(values)) - 1],
    }


@router.get("/insights")
def insights(db=Depends(get_db), user=Depends(get_current_user)):
    def counts(model):
        return dict(
            db.execute(
                select(model.status, func.count())
                .where(model.user_id == user.id)
                .group_by(model.status)
            ).all()
        )

    allocation = profile(db, user.id)
    tools = defaultdict(list)
    answered = correct = quizzes = turns = 0
    # Skip loading document text, answer bodies, quiz choices or user prompts.
    recent = (
        select(
            Message.study_data["steps"],
            Message.study_data["attempt"]["total"],
            Message.study_data["attempt"]["right"],
        )
        .join(Conversation)
        .where(Conversation.user_id == user.id, Message.role == "assistant")
        .order_by(Message.id.desc())
        .limit(LIMIT)
    )
    for steps, total, right in db.execute(recent):
        turns += 1
        if total:
            answered += total
            correct += right
            quizzes += 1
        for step in steps or []:
            duration = step.get("duration_ms")
            if (
                isinstance(duration, (float, int))
                and isfinite(duration)
                and duration >= 0
            ):
                tools[step["tool"]].append(duration)
    goals = (
        select(StudyGoal.sessions)
        .where(StudyGoal.user_id == user.id, StudyGoal.status != "archived")
        .order_by(StudyGoal.updated_at.desc(), StudyGoal.id.desc())
        .limit(LIMIT)
    )
    done = planned = 0
    for sessions in db.scalars(goals):
        done += sum(s["done"] for s in sessions)
        planned += len(sessions)
    return {
        "allocation": allocation,
        "dynamic": settings.MEMORY_DYNAMIC_ALLOCATION
        and settings.MEMORY_ADAPTIVE_RANKING,
        "ranked": settings.MEMORY_ADAPTIVE_RANKING,
        "memories": counts(Memory),
        "goals": counts(StudyGoal),
        "summaries": counts(MemoryConsolidation),
        "limit": LIMIT,
        "turns": turns,
        "sessions": {"done": done, "planned": planned},
        "practice": {"quizzes": quizzes, "answered": answered, "correct": correct},
        "tools": {tool: timing(times) for tool, times in sorted(tools.items())},
    }
