from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult


class FailingTool(AgentTool):

    @property
    def name(self) -> str:
        return "failing_tool"

    @property
    def description(self) -> str:
        return "Tool used to test agent failure handling."

    async def execute(
        self,
        context: ToolContext,
    ) -> ToolResult:

        return ToolResult(
            tool_name=self.name,
            success=False,
            error="Simulated tool failure.",
        )