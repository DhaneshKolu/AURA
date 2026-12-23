import logging

from starlette.concurrency import run_in_threadpool

from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.memory_intent import MemoryIntentService
from app.services.memory_recall import MemoryRecall
from app.services.personalization import CATEGORIES

logger = logging.getLogger(__name__)


class MemorySearchTool(AgentTool):
    @property
    def name(self) -> str:
        return "memory_search"

    @property
    def description(self) -> str:
        return "Search the user's stored memories for relevant personal information."

    def _detect_memory_type(self, query: str) -> str | None:
        return MemoryIntentService.category(query)

    async def execute(self, context: ToolContext) -> ToolResult:
        try:
            # Semantic recall can wait for an encoder shared with startup.
            # Keep synchronous database and inference work off the ASGI loop.
            focus = context.metadata.get("personalize") or context.metadata.get(
                "fact_field"
            )
            if context.metadata.get("personalize") and not context.metadata.get(
                "chunks"
            ):
                return ToolResult(
                    self.name, True, data=[], metadata={"selected_count": 0}
                )
            data, metadata = await run_in_threadpool(
                MemoryRecall(context.metadata["db"]).recall,
                context.user_id,
                context.query,
                context.top_k,
                category=CATEGORIES[focus]
                if focus
                else self._detect_memory_type(context.query),
                focus=focus,
                agent=True,
            )
            return ToolResult(
                tool_name=self.name, success=True, data=data, metadata=metadata
            )
        except Exception as exc:
            logger.exception("[MEMORY SEARCH] Execution failed")
            return ToolResult(tool_name=self.name, success=False, error=str(exc))
