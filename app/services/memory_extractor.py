import json
import re

from app.services.llm_service import LLMService


class MemoryExtractor:

    def __init__(self):
        self.llm_service = LLMService()

    def extract(
        self,
        user_message: str,
        assistant_message: str | None = None,
    ):
        """
        Determine whether the user's message contains
        a useful long-term personal fact.
        """

        prompt = f"""
You are the memory extraction component of AURA,
a personalized AI assistant.

Your task is to determine whether the USER MESSAGE
contains a useful long-term fact about the user
that should be remembered.

Store ONLY information that:

- is explicitly stated by the user
- is about the user
- may be useful in future conversations
- is reasonably stable over time

Examples that SHOULD be remembered:

User: "I prefer Java for backend development."
-> remember it.

User: "I am learning distributed systems."
-> remember it.

User: "My favorite programming language is Java."
-> remember it.

User: "I am building a project called AURA."
-> remember it.

Examples that should NOT be remembered:

User: "What is a distributed system?"

User: "Explain binary search."

User: "Help me solve this problem."

User: "Summarize this document."

User: "Hello."

Do NOT store:

- questions
- temporary requests
- greetings
- general knowledge
- facts about other people
- information provided only by the assistant
- one-time instructions
- trivial conversation
- document content
- answers to questions
- speculative information

The USER MESSAGE is the primary source of memory.
The ASSISTANT MESSAGE must NOT be treated as a user fact.

USER MESSAGE:
{user_message}

ASSISTANT MESSAGE:
{assistant_message or ""}

Return ONLY valid JSON.

If nothing should be remembered, return exactly:

{{
    "should_store": false
}}

If something should be remembered, return:

{{
    "should_store": true,
    "content": "A concise statement of the user's fact.",
    "memory_type": "FACT",
    "importance_score": 0.5
}}

Allowed memory_type values:

FACT
PREFERENCE
INTEREST
GOAL
PROJECT
SKILL

importance_score must be between 0.0 and 1.0.
"""

        try:

            response = self.llm_service.generate(
                prompt,
                json_mode=True,
            )

            return self._parse_response(
                response
            )

        except Exception as exc:

            # Memory extraction must NEVER break chat.
            print(
                f"Memory extraction failed: {exc}"
            )

            return {
                "should_store": False
            }

    def _parse_response(
        self,
        response: str,
    ):
        """
        Parse the JSON returned by the LLM.
        """

        response = response.strip()

        # Remove accidental markdown code fences.
        response = re.sub(
            r"^```json\s*|\s*```$",
            "",
            response,
            flags=re.IGNORECASE,
        ).strip()

        try:

            data = json.loads(response)

        except json.JSONDecodeError:

            print(
                "Memory extractor received invalid JSON:"
            )

            print(response)

            return {
                "should_store": False
            }

        if not isinstance(data, dict):
            return {
                "should_store": False
            }

        # -----------------------------------------------------
        # SHOULD STORE?
        # -----------------------------------------------------

        if not data.get(
            "should_store",
            False,
        ):
            return {
                "should_store": False
            }

        # -----------------------------------------------------
        # CONTENT
        # -----------------------------------------------------

        content = data.get(
            "content"
        )

        if (
            not content
            or not isinstance(content, str)
        ):
            return {
                "should_store": False
            }

        # -----------------------------------------------------
        # MEMORY TYPE
        # -----------------------------------------------------

        memory_type = data.get(
            "memory_type",
            "FACT",
        )

        allowed_types = {
            "FACT",
            "PREFERENCE",
            "INTEREST",
            "GOAL",
            "PROJECT",
            "SKILL",
        }

        if memory_type not in allowed_types:
            memory_type = "FACT"

        # -----------------------------------------------------
        # IMPORTANCE SCORE
        # -----------------------------------------------------

        try:

            importance_score = float(
                data.get(
                    "importance_score",
                    0.5,
                )
            )

        except (
            TypeError,
            ValueError,
        ):

            importance_score = 0.5

        importance_score = max(
            0.0,
            min(
                1.0,
                importance_score,
            ),
        )

        # -----------------------------------------------------
        # FINAL RESULT
        # -----------------------------------------------------

        return {
            "should_store": True,
            "content": content.strip(),
            "memory_type": memory_type,
            "importance_score": importance_score,
        }