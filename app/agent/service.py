from sqlalchemy.orm import Session

from app.agent.executor import AgentExecutor
from app.agent.planner import AgentPlanner
from app.agent.registry import ToolRegistry
from app.agent.schemas import ToolContext

from app.agent.tools.document_search import DocumentSearchTool
from app.agent.tools.memory_search import MemorySearchTool
from app.agent.tools.generation import GenerationTool
from app.agent.tools.summarization import SummarizationTool
from app.agent.tools.flashcard import FlashcardTool
from app.agent.tools.quiz import QuizTool


class AgentService:
    """
    Orchestrates planning and execution of agent tasks.
    """

    def __init__(self):

        # ---------------------------------------------------------
        # TOOL REGISTRY
        # ---------------------------------------------------------

        self.registry = ToolRegistry()

        self.registry.register(
            DocumentSearchTool()
        )

        self.registry.register(
            MemorySearchTool()
        )

        self.registry.register(
            GenerationTool()
        )

        self.registry.register(
            SummarizationTool()
        )

        self.registry.register(
            FlashcardTool()
        )

        self.registry.register(
            QuizTool()
        )

        # ---------------------------------------------------------
        # PLANNER
        # ---------------------------------------------------------

        self.planner = AgentPlanner()

        # ---------------------------------------------------------
        # EXECUTOR
        # ---------------------------------------------------------

        self.executor = AgentExecutor(
            self.registry
        )

    async def run(
        self,
        db: Session,
        user_id: int,
        query: str,
        document_id: int | None = None,
        top_k: int = 5,
    ):
        """
        Plan and execute an agent request.
        """

        # =========================================================
        # 1. CREATE PLAN
        # =========================================================

        plan = self.planner.plan(
            query
        )

        # =========================================================
        # 2. CREATE TOOL CONTEXT
        # =========================================================

        context = ToolContext(
            user_id=user_id,
            query=query,
            document_id=document_id,
            top_k=top_k,
            metadata={
                "db": db,
            },
        )

        # =========================================================
        # 3. EXECUTE PLAN
        # =========================================================

        results = await self.executor.execute(
            plan=plan,
            context=context,
        )

        answer = context.metadata.get("answer", "")

        if isinstance(answer, dict):
            answer = answer.get("answer", "")

        return {
            "answer": answer,
            "plan": plan,
            "results": results,
            "metadata": context.metadata,
        }