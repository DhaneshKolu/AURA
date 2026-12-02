import json

from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.llm_service import LLMService


class FlashcardTool(AgentTool):

    @property
    def name(self) -> str:
        return "flashcards"

    @property
    def description(self) -> str:
        return (
            "Generate study flashcards from information "
            "retrieved from the user's documents."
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
                    error="No document content was provided for flashcard generation.",
                )

            document_text = "\n\n".join(
                chunk["content"]
                for chunk in chunks
            )

            prompt = f"""
You are a study assistant.

Create 5 useful flashcards from the provided document content.

Use ONLY the information provided below.
Do not introduce outside information.

Return ONLY valid JSON.
Do not include markdown.
Do not include ```json.
Do not include any explanation outside the JSON.

The JSON must have exactly this structure:

[
  {{
    "question": "Question here",
    "answer": "Answer here"
  }}
]

DOCUMENT CONTENT:
{document_text}
"""

            llm_service = LLMService()

            raw_response = llm_service.generate(prompt)

            flashcards = json.loads(raw_response)

            if not isinstance(flashcards, list):
                raise ValueError(
                    "Ollama returned JSON, but it was not a list."
                )

            for flashcard in flashcards:

                if not isinstance(flashcard, dict):
                    raise ValueError(
                        "Invalid flashcard format."
                    )

                if (
                    "question" not in flashcard
                    or "answer" not in flashcard
                ):
                    raise ValueError(
                        "Each flashcard must contain "
                        "'question' and 'answer'."
                    )

            return ToolResult(
                tool_name=self.name,
                success=True,
                data={
                    "flashcards": flashcards,
                },
                metadata={
                    "source_chunk_count": len(chunks),
                    "flashcard_count": len(flashcards),
                },
            )

        except json.JSONDecodeError as e:

            return ToolResult(
                tool_name=self.name,
                success=False,
                error=(
                    "Ollama returned invalid JSON "
                    f"for flashcard generation: {e}"
                ),
            )

        except Exception as e:

            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
            )