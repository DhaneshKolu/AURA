"""Calendar-based study sessions with stable IDs and a fixed daily time budget."""

from collections import Counter
from copy import deepcopy
from datetime import date, datetime, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.core.config import settings
from app.goals.schemas import Change, GoalCreate
from app.models.study_goal import StudyGoal


def today():
    return datetime.now(ZoneInfo(settings.STUDY_TIMEZONE)).date()


def event(goal, text):
    goal.events = [*goal.events, {"date": today().isoformat(), "text": text}][-100:]


def distribute(sessions, start, deadline, minutes):
    """Keep finished work fixed. Never schedule past the deadline or overbook a day."""
    remaining = [s for s in sessions if not s["done"]]
    if not remaining:
        return
    if deadline < start or deadline > today() + timedelta(days=730):
        raise HTTPException(
            422, "Choose a deadline after the missed day and within two years."
        )
    spent = Counter()
    for s in sessions:
        if s["done"]:
            spent[s.get("completed_on") or s["date"]] += s["minutes"]
    days = []
    for offset in range((deadline - start).days + 1):
        key = (start + timedelta(days=offset)).isoformat()
        available = minutes - spent[key]
        if available >= 10:
            days.append((key, available))
    capacity = sum(n // 10 for _, n in days)
    if capacity < len(remaining):
        raise HTTPException(
            422,
            "There is too little time for the remaining sessions. Extend the deadline or add daily minutes.",
        )
    index = 0
    for pos, (key, available) in enumerate(days):
        left = len(remaining) - index
        if not left:
            break
        capacity -= available // 10
        take = min(
            available // 10, max(left - capacity, ceil(left / (len(days) - pos)))
        )
        for slot in range(take):
            remaining[index].update(
                date=key, minutes=available // take + int(slot < available % take)
            )
            index += 1


def new_goal(owner, request: GoalCreate, anchors=None):
    start = today()
    due = request.deadline or start + timedelta(
        days=max(request.days, len(request.topics)) - 1
    )
    if due < start:
        raise HTTPException(422, "Choose today or a future deadline.")
    topics = request.topics or [request.title]
    count = max(len(topics), request.days)
    sessions = []
    for i in range(count):
        topic = topics[i % len(topics)]
        cycle = i // len(topics)
        if count == 1:
            action = "Study the key ideas, then test yourself without notes."
        elif cycle == 0:
            action = "Learn the core ideas and try a diagnostic question."
        elif i == count - 1:
            action = "Take a timed test across the topics and correct mistakes."
        elif cycle % 2:
            action = "Solve practice problems and record mistakes."
        else:
            action = "Recall the main ideas and redo missed questions."
        if anchors and i < len(anchors):
            action += " " + anchors[i]
        sessions.append(dict(id=i + 1, topic=topic, task=action, done=False))
    distribute(sessions, start, due, request.minutes)
    goal = StudyGoal(
        user_id=owner,
        title=request.title,
        minutes=request.minutes,
        deadline=due,
        sessions=sessions,
        events=[],
        target=request.target,
        status="active",
    )
    event(goal, "Created a schedule with " + str(count) + " sessions.")
    return goal


def apply_change(goal, change: Change):
    if change.version != goal.version:
        raise HTTPException(409, "This plan changed. Reload to see the latest version.")
    sessions = deepcopy(goal.sessions)
    action = change.action
    item = next((s for s in sessions if s["id"] == change.session_id), None)
    if action in ("done", "undo", "miss") and item is None:
        raise HTTPException(422, "Select an existing session.")
    if action == "archive":
        goal.status = "archived"
        note = "Archived this goal."
    elif action == "resume" and goal.status in {"paused", "archived"}:
        goal.status = "complete" if all(s["done"] for s in sessions) else "active"
        note = "Restored this goal."
    elif goal.status != "active" and not (
        goal.status == "complete" and action == "undo"
    ):
        raise HTTPException(409, "Resume this goal or reopen a completed task first.")
    elif action == "pause":
        goal.status = "paused"
        note = "Paused this goal."
    elif action in {"done", "undo"}:
        if item["done"] == (action == "done"):
            raise HTTPException(409, "This session is already marked that way.")
        item["done"] = action == "done"
        item["completed_on"] = today().isoformat() if item["done"] else None
        goal.status = "complete" if all(s["done"] for s in sessions) else "active"
        note = (
            "Completed" if item["done"] else "Reopened"
        ) + f" session {item['id']} · {item['topic']}"
    elif action in {"miss", "score", "revise"}:
        start = today()
        if action == "miss":
            if item["done"]:
                raise HTTPException(409, "That session is already complete.")
            missed = date.fromisoformat(item["date"])
            start = max(start, missed + timedelta(days=1))
            note = f"Rescheduled after missing {missed}."
        elif action == "score":
            if change.score is None:
                raise HTTPException(422, "Enter a score between 0 and 100.")
            goal.score = change.score
            note = f"Recorded {change.score}/100."
            if change.weak:
                # Keep the relative order of prerequisites for the same topic.
                selected = [
                    s
                    for s in sessions
                    if not s["done"] and s["topic"].casefold() == change.weak.casefold()
                ]
                if selected:
                    focus = selected[0]
                    sessions.remove(focus)
                    sessions.insert(0, focus)
                else:
                    if len(sessions) >= 60:
                        raise HTTPException(
                            422,
                            "Finish or revise this plan before adding more sessions.",
                        )
                    sessions.insert(
                        0,
                        dict(
                            id=max(s["id"] for s in sessions) + 1,
                            topic=change.weak,
                            task="Review errors and solve two similar questions.",
                            done=False,
                        ),
                    )
                note += " Prioritized " + change.weak + "."
        else:
            if change.minutes is not None:
                goal.minutes = change.minutes
            if change.deadline is not None:
                goal.deadline = change.deadline
            if change.target is not None:
                goal.target = change.target
            note = (
                f"Replanned through {goal.deadline} at {goal.minutes} minutes per day."
            )
        if action != "score" or change.weak:
            distribute(sessions, start, goal.deadline, goal.minutes)
    else:
        raise HTTPException(409, "This change doesn’t apply to the current goal.")
    goal.sessions = sessions
    event(goal, note)


def describe(goal):
    distinct_days = len({s["date"] for s in goal.sessions})
    label = "Day" if distinct_days == len(goal.sessions) else "Session"
    lines = [
        f"{distinct_days}-day study plan · {goal.title}",
        f"Up to {goal.minutes} minutes per day · due {goal.deadline}",
    ]
    for n, session in enumerate(goal.sessions, 1):
        lines.append(
            f"{label} {n} · {session['date']} · {session['minutes']} min · {session['topic']} — {session['task']}"
        )
    return "\n".join(lines)


def next_step(goal):
    pending = [s for s in goal.sessions if not s["done"]]
    if not pending:
        return f"All sessions for {goal.title} are complete."
    item = pending[0]
    prefix = "Overdue" if item["date"] < today().isoformat() else "Next session"
    return f"{prefix} · {goal.title} · {item['date']}\n{item['topic']} · {item['minutes']} min\n{item['task']}"
