import asyncio
import json

from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.llm_service import LLMService
from app.services.quiz_practice import practice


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

            if context.metadata.get(
                "retrieval_mode"
            ) == "general" and context.query.casefold().strip().rstrip(".!?") in {
                "create flashcards from my documents",
                "flashcards",
                "make flashcards",
                "create flashcards",
                "flash cards",
            }:
                items = practice(chunks)
                if len(items) == 5:
                    cards = [
                        dict(question=item["question"], answer=item["explanation"])
                        for item in items
                    ]
                    context.metadata["chunks"] = list(
                        {
                            source["chunk_id"]: source
                            for source in [
                                next(
                                    row
                                    for row in chunks
                                    if card["answer"]
                                    in " ".join(row["content"].split())
                                )
                                for card in cards
                            ]
                        }.values()
                    )
                    return ToolResult(
                        self.name,
                        True,
                        data={"flashcards": cards},
                        metadata={"method": "practice"},
                    )

            if len(chunks) > 4:
                chunks = [chunks[round(i * (len(chunks) - 1) / 3)] for i in range(4)]
                context.metadata["chunks"] = chunks
            document_text = "\n\n".join(chunk["content"][:700] for chunk in chunks)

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

            raw_response = await asyncio.to_thread(
                llm_service.generate, prompt, max_tokens=512, timeout=60
            )

            flashcards = json.loads(raw_response)

            if not isinstance(flashcards, list) or len(flashcards) != 5:
                raise ValueError("Expected five flashcards.")

            for flashcard in flashcards:
                if not isinstance(flashcard, dict) or not all(
                    isinstance(flashcard.get(field), str) and flashcard[field].strip()
                    for field in ("answer", "question")
                ):
                    raise ValueError("Invalid flashcard format.")

                if "question" not in flashcard or "answer" not in flashcard:
                    raise ValueError(
                        "Each flashcard must contain 'question' and 'answer'."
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
                    **llm_service.last_usage,
                },
            )

        except json.JSONDecodeError as e:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=(f"Ollama returned invalid JSON for flashcard generation: {e}"),
            )

        except Exception as e:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
            )
