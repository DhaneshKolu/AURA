import asyncio
from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.llm_service import LLMService


class GenerationTool(AgentTool):

    @property
    def name(self) -> str:
        return "generate"

    @property
    def description(self) -> str:
        return (
            "Generate a natural-language response using "
            "the configured local LLM."
        )

    async def execute(
        self,
        context: ToolContext,
    ) -> ToolResult:

        try:
            llm_service = LLMService()

            prompt = context.metadata.get("prompt")

            if not prompt:
                return ToolResult(
                    tool_name=self.name,
                    success=False,
                    error="Generation prompt is missing.",
                )

            answer = await asyncio.to_thread(llm_service.generate, prompt)

            return ToolResult(
                tool_name=self.name,
                success=True,
                metadata=llm_service.last_usage,
                data={
                    "answer": answer,
                },
            )

        except Exception as e:

            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
            )