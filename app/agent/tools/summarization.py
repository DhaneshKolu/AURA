from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.llm_service import LLMService


class SummarizationTool(AgentTool):

    @property
    def name(self) -> str:
        return "summarize"

    @property
    def description(self) -> str:
        return (
            "Summarize information retrieved from "
            "the user's documents."
        )

    async def execute(
        self,
        context: ToolContext,
    ) -> ToolResult:

        try:
            chunks = context.metadata.get("chunks")

            if not chunks:
                return ToolResult(
                    tool_name=self.name,
                    success=False,
                    error="No document content was provided for summarization.",
                )

            # Combine retrieved document chunks.
            document_text = "\n\n".join(
                chunk["content"]
                for chunk in chunks
            )

            prompt = f"""
You are a document summarization assistant.

Summarize the following content clearly and concisely.

Use only the information provided below.
Do not add information that is not present in the content.

DOCUMENT CONTENT:
{document_text}

SUMMARY:
"""

            llm_service = LLMService()

            summary = llm_service.generate(prompt)

            return ToolResult(
                tool_name=self.name,
                success=True,
                data={
                    "summary": summary,
                },
                metadata={
                    "source_chunk_count": len(chunks),
                },
            )

        except Exception as e:

            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
            )