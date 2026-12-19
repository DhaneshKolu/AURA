import logging

from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.memory_intent import MemoryIntentService
from app.services.memory_recall import MemoryRecall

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
            data, metadata = MemoryRecall(context.metadata["db"]).recall(
                context.user_id,
                context.query,
                context.top_k,
                category=self._detect_memory_type(context.query),
                agent=True,
            )
            return ToolResult(
                tool_name=self.name, success=True, data=data, metadata=metadata
            )
        except Exception as exc:
            logger.exception("[MEMORY SEARCH] Execution failed")
            return ToolResult(tool_name=self.name, success=False, error=str(exc))
