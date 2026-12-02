import json

from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.llm_service import LLMService


class QuizTool(AgentTool):

    @property
    def name(self) -> str:
        return "quiz"

    @property
    def description(self) -> str:
        return (
            "Generate a multiple-choice quiz from information "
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
                    error=(
                        "No document content was provided "
                        "for quiz generation."
                    ),
                )

            document_text = "\n\n".join(
                chunk["content"]
                for chunk in chunks
            )

            prompt = f"""
You are a study assistant.

Create exactly 5 multiple-choice questions from the
provided document content.

Use ONLY the information provided below.
Do not introduce outside information.

STRICT OUTPUT RULES:

1. Return ONLY valid JSON.
2. Return exactly 5 questions.
3. Each question must have exactly 4 options.
4. "correct_answer" must exactly match one of the options.
5. Every string must be completely closed with quotation marks.
6. Every object must be completely closed with }}.
7. The JSON array must be completely closed with ].
8. Do not stop in the middle of a question.
9. Do not include markdown.
10. Do not include ```json.
11. Do not include any explanation outside the JSON.
12. Every question and answer must be directly supported
    by the provided document content.
13. Do not create a question about something that the
    document does not explicitly state.

Return exactly this structure:

[
  {{
    "question": "Question here",
    "options": [
      "Option A",
      "Option B",
      "Option C",
      "Option D"
    ],
    "correct_answer": "Option A",
    "explanation": "Brief explanation based only on the document."
  }}
]

Before returning the answer, make sure the entire JSON
document is syntactically valid and completely closed.

DOCUMENT CONTENT:
{document_text}
"""

            llm_service = LLMService()

            raw_response = llm_service.generate(prompt)

            quiz = json.loads(raw_response)

            if not isinstance(quiz, list):
                raise ValueError(
                    "Ollama returned JSON, but it was not a list."
                )

            if len(quiz) != 5:
                raise ValueError(
                    f"Expected exactly 5 questions, "
                    f"but received {len(quiz)}."
                )

            for question in quiz:

                if not isinstance(question, dict):
                    raise ValueError(
                        "Invalid quiz question format."
                    )

                required_fields = {
                    "question",
                    "options",
                    "correct_answer",
                    "explanation",
                }

                if not required_fields.issubset(
                    question.keys()
                ):
                    raise ValueError(
                        "Each quiz question must contain "
                        "question, options, correct_answer, "
                        "and explanation."
                    )

                options = question["options"]

                if not isinstance(options, list):
                    raise ValueError(
                        "Quiz options must be a list."
                    )

                if len(options) != 4:
                    raise ValueError(
                        "Each quiz question must have exactly "
                        "4 options."
                    )

                if question["correct_answer"] not in options:
                    raise ValueError(
                        "correct_answer must match one "
                        "of the options."
                    )

            return ToolResult(
                tool_name=self.name,
                success=True,
                data={
                    "quiz": quiz,
                },
                metadata={
                    "source_chunk_count": len(chunks),
                    "question_count": len(quiz),
                },
            )

        except json.JSONDecodeError as e:

            return ToolResult(
                tool_name=self.name,
                success=False,
                error=(
                    "Ollama returned invalid JSON "
                    f"for quiz generation: {e}"
                ),
            )

        except Exception as e:

            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
            )