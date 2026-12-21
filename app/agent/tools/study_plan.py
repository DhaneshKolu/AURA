"""Local study schedule for a file, explicit subject or current learning activity."""

import re
from app.agent.base import AgentTool
from app.agent.schemas import ToolResult
from app.models.document import Document
from app.models.memory import Memory
from app.services.retrieval_service import RetrievalService
from app.agent.tools.summarization import highlights


class StudyPlanTool(AgentTool):
    name = "study_plan"
    description = "Build a study schedule without a model round trip."

    async def execute(self, context):
        db = context.metadata["db"]
        query = context.query.strip(" .!?")
        duration = re.search(r"\b(\d{1,3})[ -]days?\b", query, re.I)
        days = max(1, min(30, int(duration[1]))) if duration else 7
        topic = re.search(
            r"\b(?:plan|schedule)(?: for me)? (?:on|for|about|to study) (.+)",
            query,
            re.I,
        )
        subject = (
            re.split(r"\s+(?:in|over|for) \d+[ -]days?", topic[1], flags=re.I)[0]
            if topic
            else ""
        )
        if re.fullmatch(
            r"(?:me|\d+[ -]days?|my documents?|this (?:file|document))", subject, re.I
        ):
            subject = ""
        anchors = []
        if context.document_id:
            doc = (
                db.query(Document)
                .filter_by(id=context.document_id, user_id=context.user_id)
                .first()
            )
            if doc:
                subject = subject + " · " + doc.filename if subject else doc.filename
                chunks = RetrievalService().get_all_user_chunks(
                    db, context.user_id, doc.id
                )
                points = highlights(chunks, query, min(days, 6))
                indices = list(dict.fromkeys(i for i, _ in points))
                context.metadata["chunks"] = [chunks[i] for i in indices]
                anchors = [
                    f"Explain without notes: “{line}” [{indices.index(i) + 1}]"
                    for i, line in points
                ]
        if not subject:
            skill = (
                db.query(Memory.content)
                .filter_by(
                    user_id=context.user_id, status="ACTIVE", memory_type="SKILL"
                )
                .order_by(Memory.created_at.desc(), Memory.id.desc())
                .limit(20)
            )
            for (text,) in skill:
                current = re.fullmatch(
                    r"I am (?:currently )?(?:learning|studying) (.+)", text, re.I
                )
                if current:
                    subject = current[1].rstrip(".")
                    break
        lines = [
            f"{days}-day study plan · {subject[:160] or 'Choose one topic'}",
            "Suggested pace · 45 minutes per day\n",
        ]
        for day in range(1, days + 1):
            if days == 1:
                task = "Read for 15 min, practice for 20 min and recall the key ideas for 10 min."
            elif day == 1:
                task = "Skim the material for 15 min. List the main topics, then try a 30 min diagnostic without notes."
            elif day == days:
                task = "Take a 30 min timed test. Spend 15 min correcting mistakes and marking what to revisit."
            elif day % 3 == 0:
                task = "Recall previous topics for 10 min. Redo missed questions for 25 min and explain one solution aloud for 10 min."
            else:
                task = f"Study section {day - 1 - (day - 1) // 3} for 20 min. Solve three examples for 15 min and make recall cards for 10 min."
            if anchors and (day != days or days == 1):
                task += " " + anchors.pop(0)
            lines.append(f"Day {day}  ·  {task}")
        lines.append(
            "\nTo change the schedule, try “Create a 3-day study plan for networking”."
        )
        return ToolResult(self.name, True, data={"answer": "\n".join(lines)})
