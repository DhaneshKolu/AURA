"""Authenticated updates to study schedules and quiz attempts."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy import update as sql_update
from sqlalchemy.orm.exc import StaleDataError

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.goals.schedule import apply_change, new_goal, today
from app.goals.schemas import Answer, Change, GoalCreate
from app.models import Conversation, Message, StudyGoal
from app.services.quiz_practice import normalize_answer

router = APIRouter(prefix="/goals", tags=["Goals"])


def owned(db, owner, key, lock=False):
    query = select(StudyGoal).filter_by(id=key, user_id=owner)
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Goal not found.")
    return row


def view(goal):
    return {
        field: getattr(goal, field)
        for field in (
            "id",
            "title",
            "deadline",
            "minutes",
            "target",
            "score",
            "sessions",
            "events",
            "status",
            "version",
            "conversation_id",
        )
    } | {"today": today()}


@router.get("")
def goals(
    conversation_id: int | None = None,
    db=Depends(get_db),
    user=Depends(get_current_user),
):
    stmt = select(StudyGoal).filter_by(user_id=user.id)
    if conversation_id is not None:
        stmt = stmt.filter_by(conversation_id=conversation_id)
    return [
        view(g)
        for g in db.scalars(
            stmt.order_by(StudyGoal.updated_at.desc(), StudyGoal.id.desc())
        )
    ]


@router.post("", status_code=201)
def create(data: GoalCreate, db=Depends(get_db), user=Depends(get_current_user)):
    goal = new_goal(user.id, data)
    db.add(goal)
    db.commit()
    return view(goal)


@router.get("/{key}")
def get(key: int, db=Depends(get_db), user=Depends(get_current_user)):
    return view(owned(db, user.id, key))


@router.patch("/{key}")
def update(key: int, data: Change, db=Depends(get_db), user=Depends(get_current_user)):
    goal = owned(db, user.id, key, True)
    apply_change(goal, data)
    try:
        db.commit()
    except StaleDataError as exc:
        db.rollback()
        raise HTTPException(409, "Your plan changed. Refresh to continue.") from exc
    return view(goal)


@router.put("/practice/{message_id}")
def practice(
    message_id: int, data: Answer, db=Depends(get_db), user=Depends(get_current_user)
):
    row = db.scalar(
        select(Message)
        .join(Conversation)
        .where(
            Message.id == message_id,
            Message.role == "assistant",
            Conversation.user_id == user.id,
        )
        .with_for_update(of=Message)
    )
    if not row or not (row.study_data or {}).get("quiz"):
        raise HTTPException(404, "Quiz not found.")
    quiz = row.study_data["quiz"]
    full = list(range(len(quiz)))
    state = row.study_data.get("attempt", {"round": full, "answers": [], "version": 0})
    if state["version"] != data.version:
        raise HTTPException(409, "Quiz progress changed. Reload to continue.")
    order, answers = state["round"], state["answers"]
    total = state.get("total", len(answers))
    right = state.get("right", sum(a["correct"] for a in answers))
    if data.action == "answer":
        if len(answers) >= len(order) or data.index != order[len(answers)]:
            raise HTTPException(409, "Answer the current question first.")
        item = quiz[data.index]
        value = data.choice
        if item["options"] and value not in item["options"]:
            raise HTTPException(422, "Choose an available answer.")
        correct = (
            value == item["correct_answer"]
            if item["options"]
            else normalize_answer(value) == normalize_answer(item["correct_answer"])
        )
        total += 1
        right += int(correct)
        answers = [*answers, dict(index=data.index, choice=value, correct=correct)]
    elif data.action == "retry":
        missed = [a["index"] for a in answers if not a["correct"]]
        if not missed or len(answers) != len(order):
            raise HTTPException(409, "Finish the quiz before reviewing mistakes.")
        order, answers = missed, []
    else:
        order, answers = full, []
    state = dict(
        version=data.version + 1, round=order, answers=answers, total=total, right=right
    )
    # PostgreSQL locks the row. The compare-and-set also guards SQLite, where
    # SELECT FOR UPDATE is ignored.
    version = Message.study_data["attempt"]["version"].as_integer()
    saved = db.execute(
        sql_update(Message)
        .where(Message.id == row.id, func.coalesce(version, 0) == data.version)
        .values(study_data={**row.study_data, "attempt": state})
        .execution_options(synchronize_session=False)
    )
    if saved.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Quiz progress changed. Reload to continue.")
    db.commit()
    return state
