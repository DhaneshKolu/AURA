"""Local study schedule for a file, explicit subject or current learning activity."""

from app.goals.conversation import parameters, plan_subject
from app.goals.schemas import GoalCreate
from app.goals.schedule import new_goal, describe
from app.agent.base import AgentTool
from app.agent.schemas import ToolResult
from app.models.document import Document
from app.models.memory import Memory
from app.services.memory_intent import MemoryIntentService
from app.services.retrieval_service import RetrievalService
from app.agent.tools.summarization import highlights


class StudyPlanTool(AgentTool):
    name = "study_plan"
    description = "Build a study schedule without a model round trip."

    async def execute(self, context):
        db = context.metadata["db"]
        query = context.query.strip(" .!?")
        days, minutes, deadline, target = parameters(query)
        subject = plan_subject(query)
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
                current = MemoryIntentService.learning_topic(text)
                if current:
                    subject = current
                    break
        plan = new_goal(
            context.user_id,
            GoalCreate(
                title=subject[:180] or "Choose one topic",
                minutes=minutes or 45,
                days=days,
                deadline=deadline,
                target=target,
            ),
            anchors,
        )
        return ToolResult(
            self.name,
            True,
            data={"answer": describe(plan), "goal": plan if subject else None},
        )
