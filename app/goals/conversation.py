"""Explicit scheduling intents. Keep changes in the same transaction as chat replies."""

import re
from datetime import date, timedelta
from time import perf_counter

from fastapi import HTTPException
from sqlalchemy import select

from app.agent.schemas import ToolResult
from app.goals.schedule import apply_change, describe, new_goal, next_step, today
from app.goals.schemas import Change, GoalCreate
from app.models import Conversation, Memory, Message, StudyGoal

TIME = re.compile(
    r"\b(\d{1,4}(?:\.\d{1,3})?|one|two|three|four|five|six|half)\s*(hours?|hrs?|h|minutes?|mins?|m)\b(?:\s*(?:a day|every day|per day|daily|/day))?",
    re.IGNORECASE,
)
DUE = re.compile(
    r"\b(?:by|before|until|deadline(?: is)?)\s+(\d{4}-\d\d-\d\d)\b", re.IGNORECASE
)
SCORE = re.compile(
    r"\b(?:target(?: is)?|aiming for|score)\s+(\d{1,3})(?:\s*marks?)?", re.IGNORECASE
)
DAYS = re.compile(r"\b(\d{1,3})[ -]days?\b", re.IGNORECASE)


def parameters(query):
    days = DAYS.search(query)
    due = DUE.search(query)
    score = SCORE.search(query)
    time = TIME.search(query)
    minutes = None
    if re.search(r"\d{5,}(?:\.\d+)?\s*(?:h|m)", query, re.IGNORECASE):
        raise HTTPException(422, "Choose between 10 minutes and 12 hours a day.")
    if time:
        value = time[1].lower()
        words = dict(one=1, two=2, three=3, four=4, five=5, six=6, half=0.5)
        minutes = int(
            (words[value] if value in words else float(value))
            * (60 if time[2].lower().startswith("h") else 1)
        )
        if not 10 <= minutes <= 720:
            raise HTTPException(422, "Choose between 10 minutes and 12 hours a day.")
    try:
        deadline = date.fromisoformat(due[1]) if due else None
    except ValueError as exc:
        raise HTTPException(422, "Use a real date in YYYY-MM-DD format.") from exc
    if score and int(score[1]) > 100:
        raise HTTPException(422, "Enter a target score out of 100.")
    duration = (
        int(days[1])
        if days
        else min(30, (deadline - today()).days + 1)
        if deadline
        else 7
    )
    if not 1 <= duration <= 30:
        raise HTTPException(
            422, "Choose 1 to 30 study days and a current or future deadline."
        )
    return duration, minutes, deadline, int(score[1]) if score else None


def plan_subject(query):
    subject = re.search(
        r"\b(?:plan|schedule)(?: for me)? (?:on|for|about|to study) (.+)",
        query,
        re.IGNORECASE,
    )
    if not subject:
        subject = re.search(
            r"^(?:track (?:my goal of )?|i am preparing for )(.+)", query, re.IGNORECASE
        )
    if not subject:
        return ""
    value = re.sub(r"^(?:me )?to (?:prepare for|study) ", "", subject[1], flags=re.I)
    value = re.split(
        r"(?:[.!?]\s+|[,;]\s*(?:i |my |with |target |by |\d)|\s+(?:in|over|for)\s+\d+[ -]days?\b|\s+(?:with |for )?(?=\d+(?:\.\d+)?\s*(?:hours?|hrs?|minutes?|mins?)\b))",
        value,
        flags=re.IGNORECASE,
    )[0]
    value = DUE.split(value)[0]
    value = SCORE.split(value)[0].strip(" .,-")
    if re.fullmatch(
        r"me|\d+[ -]days?|my documents?|this (?:file|document)", value, re.IGNORECASE
    ):
        return ""
    return value[:180]


def goal_turn(db, owner, conversation, document_id, question):
    start = perf_counter()
    q = " ".join(question.split()).rstrip(" .?!")

    def result(text, goal=None):
        tool = ToolResult(
            "goal_progress",
            True,
            data={"answer": text, "goal_id": goal.id if goal else None},
            execution_time_ms=(perf_counter() - start) * 1000,
        )
        return {"results": [tool], "metadata": {}}

    if re.fullmatch(r"(?:show|list|what are) my (?:study )?goals", q, re.IGNORECASE):
        tracked = db.scalars(
            select(StudyGoal)
            .where(
                StudyGoal.user_id == owner, StudyGoal.status.in_(["active", "paused"])
            )
            .order_by(StudyGoal.updated_at.desc())
            .limit(10)
        ).all()
        if not tracked:
            return None
        lines = [
            f"{g.title} · {sum(s['done'] for s in g.sessions)}/{len(g.sessions)} complete · {g.status}"
            for g in tracked
        ]
        saved = db.scalars(
            select(Memory.content)
            .filter_by(user_id=owner, status="ACTIVE", memory_type="GOAL")
            .order_by(Memory.id.desc())
            .limit(5)
        )
        lines.extend(
            "Remembered · " + text
            for text in saved
            if not re.search(r"\b(?:achieved|abandoned|dropped)\b", text, re.IGNORECASE)
        )
        return result(
            "Your current goals\n" + "\n".join(lines),
            tracked[0] if len(tracked) == 1 else None,
        )
    if re.search(r"\b(?:missed|wrong|mistakes)\b", q, re.IGNORECASE) and re.search(
        r"\b(?:quiz|questions?)\b", q, re.IGNORECASE
    ):
        stmt = (
            select(Message.study_data)
            .join(Conversation)
            .where(
                Conversation.user_id == owner,
                Message.role == "assistant",
                Message.study_data["attempt"]["version"].as_integer() > 0,
            )
            .order_by(Message.id.desc())
            .limit(30)
        )
        if conversation:
            stmt = stmt.where(Conversation.id == conversation.id)
        for data in db.scalars(stmt):
            if data.get("scope") != document_id:
                continue
            mistakes = [
                a["index"] for a in data["attempt"]["answers"] if not a["correct"]
            ]
            if not mistakes:
                return result(
                    "No missed questions in your latest round. Try another quiz to find topics to review."
                )
            if re.match(
                r"^(?:please )?(?:create|make|build|prepare|give me) (?:a )?(?:\d+[ -]day )?(?:study |review )?plan\b",
                q,
                re.I,
            ):
                days, minutes, due, target = parameters(q)
                topics = [
                    f"Question {i + 1} · " + data["quiz"][i]["correct_answer"][:75]
                    for i in mistakes
                ]
                schedule = new_goal(
                    owner,
                    GoalCreate(
                        title="Review missed quiz questions",
                        topics=topics,
                        days=days if DAYS.search(q) else len(topics),
                        minutes=minutes or 30,
                        deadline=due,
                        target=target,
                    ),
                    [data["quiz"][i]["explanation"][:350] for i in mistakes],
                )
                turn = result(describe(schedule))
                turn["results"][0].data["goal"] = schedule
                return turn
            return result(
                "Review these answers from your latest quiz.\n"
                + "\n".join(
                    f"Question {i + 1} · {data['quiz'][i]['explanation']}"
                    for i in mistakes
                )
            )
        return result(
            "Answer a quiz in this chat first, then ask which questions you missed."
        )

    missed = re.fullmatch(
        r"(?:i )?missed (?:day|session) (\d{1,3})(?:[,. ]+(?:please )?(?:reschedule|replan)(?: (?:the |my )?(?:remaining topics|plan|rest))?)?",
        q,
        re.IGNORECASE,
    )
    replan = re.fullmatch(
        r"(?:please )?(?:reschedule|replan|revise|adjust)(?: my| the| this)? (?:remaining topics|schedule|plan|study plan)(?: (?:for|by|with|until|to) .+)?",
        q,
        re.IGNORECASE,
    )
    if (
        not replan
        and TIME.search(q)
        and re.fullmatch(
            r"i (?:now )?(?:only )?(?:have|can study for) (?:only )?(?:\d+(?:\.\d+)?|one|two|three|four|five|six|half)\s*(?:hours?|hrs?|h|minutes?|mins?|m) (?:a day|every day|per day|daily)(?: now)?[., ]+(?:please )?(?:update|adjust|revise|reschedule) my (?:study )?plan",
            q,
            re.I,
        )
    ):
        replan = True
    score = re.fullmatch(
        r"i (?:scored|got) (\d{1,3})(?:/100| marks)?(?: in (?:my |a )?(?:mock|test)(?: test)?)?(?:[, ]+(?:and )?(?:struggled with|weak in|weak area is) (.{1,100}))?",
        q,
        re.IGNORECASE,
    )
    if score and re.fullmatch(r"i got \d{1,3}", q, re.I):
        score = None
    progress = re.fullmatch(
        r"(?:what (?:should|do|can) i study today|what(?:'s| is) next|show my (?:study )?(?:plan|progress)|what have i completed(?: this week)?|how am i doing)",
        q,
        re.IGNORECASE,
    )
    done = re.fullmatch(
        r"(?:i (?:have )?)?(?:completed|finished|mark) (?:day|session) (\d{1,3})(?: (?:done|complete))?",
        q,
        re.IGNORECASE,
    )
    if not any((missed, replan, score, progress, done)):
        return None
    writing = not progress
    stmt = (
        select(StudyGoal)
        .filter_by(user_id=owner, status="active")
        .order_by(StudyGoal.updated_at.desc(), StudyGoal.id.desc())
    )
    if writing:
        stmt = stmt.with_for_update()
    goal = None
    if conversation:
        linked = db.scalars(
            stmt.filter_by(conversation_id=conversation.id).limit(2)
        ).all()
        if len(linked) > 1 and writing:
            return result(
                "This chat has several plans. Open Goals to choose which one to update."
            )
        if linked:
            goal = linked[0]
        elif writing and db.scalar(
            select(StudyGoal.id)
            .filter_by(user_id=owner, conversation_id=conversation.id)
            .limit(1)
        ):
            return result(
                "The plan in this chat is no longer active. Open Goals to resume it or reopen a session."
            )
    if not goal:
        active = db.scalars(stmt.limit(2)).all()
        if len(active) > 1:
            return result(
                "You have several active goals. Open the plan you want in Goals or return to its original conversation."
            )
        if not active:
            return result(
                "Create a study plan first. Try “Create a 7-day study plan for networking with 2 hours per day”."
            )
        goal = active[0]
    if progress:
        completed = [s for s in goal.sessions if s["done"]]
        if "this week" in q.lower():
            monday = (today() - timedelta(days=today().weekday())).isoformat()
            completed = [s for s in completed if s["completed_on"] >= monday]
            return result(
                "Completed this week · "
                + (", ".join(s["topic"] for s in completed) or "No sessions yet."),
                goal,
            )
        scoreline = ""
        if goal.score is not None:
            scoreline = f"Latest score {goal.score}/100."
            if goal.target is not None:
                gap = goal.target - goal.score
                scoreline += (
                    f" {gap} more marks to reach {goal.target}."
                    if gap > 0
                    else " Target reached."
                )
            scoreline += "\n"
        return result(
            f"{len(completed)} of {len(goal.sessions)} sessions complete.\n"
            + scoreline
            + next_step(goal),
            goal,
        )
    if missed or done:
        day = int((missed or done)[1])
        if not 1 <= day <= len(goal.sessions):
            return result(f"Choose a day from 1 to {len(goal.sessions)}.", goal)
        change = Change(
            version=goal.version, action="miss" if missed else "done", session_id=day
        )
    elif score:
        if int(score[1]) > 100:
            return result("Enter a score out of 100.", goal)
        change = Change(
            version=goal.version, action="score", score=int(score[1]), weak=score[2]
        )
    else:
        days, minutes, deadline, _ = parameters(q)
        if not any((minutes, deadline, DAYS.search(q))) and re.search(
            r"\b(?:for|by|with|until|to)\b", q, re.IGNORECASE
        ):
            return result(
                "Tell me the time available or a deadline. Try “Reschedule my plan for 5 days” or “Reschedule my plan by YYYY-MM-DD”.",
                goal,
            )
        if DAYS.search(q) and not deadline:
            deadline = today() + timedelta(days=days - 1)
        change = Change(
            version=goal.version, action="revise", minutes=minutes, deadline=deadline
        )
    apply_change(goal, change)
    return result(goal.events[-1]["text"] + "\n" + next_step(goal), goal)
