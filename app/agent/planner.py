import re

from app.agent.schemas import AgentPlan, PlanStep
from app.services.conversation_intents import document_intent, outline_subject
from app.services.memory_intent import MemoryIntentService
from app.services.personalization import opt_out, task_filter
from app.services.quiz_practice import practice_request


class AgentPlanner:
    """
    Plan explicit commands and memory operations. The chat router refines
    ordinary document questions using the selected file and recent turns.
    """

    def plan(self, query: str) -> AgentPlan:

        query_lower = " ".join(query.lower().split())
        if re.match(
            r"^(?:(?:can|could|would) you )?(?:please )?(?:(?:create|make|design|build|give|generate|prepare|suggest|draft) (?:me )?(?:a |an |my )?(?:\d+[ -]day )?)?(?:study|revision|learning) (?:plan|schedule)\b",
            query_lower,
        ):
            return AgentPlan(steps=[PlanStep(tool_name="study_plan")])

        if (
            re.match(
                r"^(?:please )?(?:make|build|create|give) (?:me )?(?:a |my )?(?:\d+[ -]day )?plan (?:for|to study) ",
                query_lower,
            )
            or query_lower.startswith("track my goal of ")
            or (
                query_lower.startswith("i am preparing for ")
                and "target" in query_lower
                and re.search(r"\b(?:daily|every day|per day|a day)\b", query_lower)
            )
        ):
            return AgentPlan(steps=[PlanStep(tool_name="study_plan")])
        # A file overview has no topical search terms. Sample the selected
        # document directly instead of embedding the words "this PDF".
        if intent := document_intent(query):
            return AgentPlan(
                steps=[
                    PlanStep(
                        tool_name="document_search",
                        metadata={"retrieval_mode": "general"},
                    ),
                    PlanStep(tool_name="summarize", metadata={"intent": intent}),
                ]
            )
        if subject := outline_subject(query):
            return AgentPlan(
                steps=[
                    PlanStep("document_search", {"topic_query": subject}),
                    PlanStep("summarize"),
                ]
            )
        practice = practice_request(query)
        if practice and not practice.from_answer:
            return AgentPlan(
                steps=[
                    PlanStep(
                        tool_name="document_search",
                        metadata={"retrieval_mode": "general"},
                    ),
                    PlanStep(tool_name=practice.tool, metadata={"practice": practice}),
                ]
            )

        # --------------------------------
        # Detect general document request
        # --------------------------------

        general_document_request = (
            "my documents" in query_lower
            or "my uploaded documents" in query_lower
            or "my files" in query_lower
            or "uploaded files" in query_lower
            or "everything i uploaded" in query_lower
            or "all my documents" in query_lower
            or "this document" in query_lower
            or "this file" in query_lower
            or "the document" in query_lower
            or "the file" in query_lower
        )

        # An explicit action may include a subject ("Make flashcards on TCP").
        # Merely mentioning an exercise in a question must not start one.
        action = re.match(
            r"^(?:(?:can|could|would) you )?(?:please )?"
            r"(?:(?:create|write|generate|make|give|prepare|build)(?: me)? )?"
            r"(?:(?:a|an|some|\d+) )?(?:(?:quick|detailed|ai|short|practice) )?"
            r"(?:(?P<quiz>quiz(?: me)?|mcqs?|multiple[- ]choice(?: questions?)?|test me)"
            r"|(?P<cards>flash ?cards?)|(?P<summary>summari[sz]e|summary))\b",
            query_lower,
        )
        if action:
            tool = {"quiz": "quiz", "cards": "flashcards", "summary": "summarize"}[
                action.lastgroup
            ]
            suffix = query_lower[action.end() :].strip(" .!?")
            broad = general_document_request or suffix in {
                "",
                "it",
                "this",
                "everything",
                "my document",
                "my file",
                "my uploaded document",
            }
            return AgentPlan(
                steps=[
                    PlanStep(
                        "document_search",
                        {"retrieval_mode": "general"} if broad else {},
                    ),
                    PlanStep(tool),
                ]
            )

        # --------------------------------
        # Personal context is opt-in and scoped to the requested task.
        focus = task_filter(query_lower)
        if focus:
            return AgentPlan(
                steps=[
                    PlanStep(tool_name="document_search"),
                    PlanStep(
                        tool_name="memory_search", metadata={"personalize": focus}
                    ),
                    PlanStep(tool_name="generate"),
                ]
            )
        if query_lower.rstrip(".?!") in {
            "where do i live",
            "where am i living",
            "what is my occupation",
            "what is my job",
        }:
            key = "location" if query_lower.startswith("where") else "occupation"
            return AgentPlan(
                steps=[
                    PlanStep(tool_name="memory_search", metadata={"fact_field": key}),
                    PlanStep(tool_name="generate"),
                ]
            )

        # Memory-related queries
        # --------------------------------

        if (
            not general_document_request
            and not opt_out(query_lower)
            and (
                MemoryIntentService.category(query) is not None
                or "remember" in query_lower
                or "about me" in query_lower
                or "where do i live" in query_lower
                or "what is my name" in query_lower
            )
        ):
            return AgentPlan(
                steps=[
                    PlanStep(tool_name="memory_search"),
                    PlanStep(tool_name="generate"),
                ]
            )
        # --------------------------------
        # Default
        # --------------------------------

        return AgentPlan(
            steps=[
                PlanStep(tool_name="document_search"),
                PlanStep(tool_name="generate"),
            ]
        )
