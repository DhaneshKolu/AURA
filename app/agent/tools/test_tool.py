from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult


class TestTool(AgentTool):

    @property
    def name(self) -> str:
        return "test_tool"

    @property
    def description(self) -> str:
        return "A temporary tool used to test the agent framework."

    async def execute(self, context: ToolContext) -> ToolResult:
        return ToolResult(
            tool_name=self.name,
            success=True,
            data={
                "message": f"Received query: {context.query}",
                "user_id": context.user_id,
            },
        )