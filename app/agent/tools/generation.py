import asyncio
from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.llm_service import LLMService
from app.services.memory_intent import MemoryIntentService


def learning_answer(query, memories):
    """Render only simple recall requests from already authorized, ranked records."""
    normalized = " ".join(query.casefold().split()).rstrip("?.!")
    normalized = normalized.removeprefix("do you remember ")
    if normalized not in MemoryIntentService.LEARNING_QUERIES or not memories:
        return None
    topics = []
    for row in memories:
        topic = MemoryIntentService.learning_topic(row["content"])
        if not topic:
            return None
        if topic not in topics:
            topics.append(topic)
    if len(topics) == 1:
        return f"You are learning {topics[0]}."
    return "Your current study topics include\n" + "\n".join(f"• {t}" for t in topics)


class GenerationTool(AgentTool):
    @property
    def name(self) -> str:
        return "generate"

    @property
    def description(self) -> str:
        return "Generate a natural-language response using the configured local LLM."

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

            if "memories" in context.metadata and not context.metadata["memories"]:
                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    data={
                        "answer": "I couldn't find a matching active memory. You can tell me what to remember."
                    },
                )

            direct = learning_answer(context.query, context.metadata.get("memories"))
            if direct:
                return ToolResult(self.name, True, data={"answer": direct})

            answer = await asyncio.to_thread(
                llm_service.generate, prompt, max_tokens=320, timeout=90
            )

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
