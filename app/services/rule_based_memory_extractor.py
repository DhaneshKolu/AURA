import re

from app.services.conversation_intents import introduction


class RuleBasedMemoryExtractor:
    PATTERNS = {
        "FACT": (
            r"i (?:live in|now live in|moved to|have moved to|relocated to|work as|now work as|started working as)\s+.+",
        ),
        "GOAL": (
            r"i (?:have )?(?:achieved|dropped|abandoned) my (?:career )?goal(?: of)?\s+.+",
            r"my (?:career )?goal is\s+.+",
            r"my (?:career )?aim is\s+.+",
            r"i aim to\s+.+",
            r"i aspire to\s+.+",
            r"i want to become\s+.+",
        ),
        "PREFERENCE": (
            r"i (?:now )?prefer\s+.+",
            r"i no longer prefer\s+.+",
            r"my preference is\s+.+",
        ),
        "SKILL": (
            r"i (?:am now skilled in|(?:have )?finished (?:learning|studying))\s+.+",
            r"i am (?:currently )?learning\s+.+",
            r"i am (?:currently )?studying\s+.+",
            r"i am skilled in\s+.+",
        ),
        "PROJECT": (
            r"i (?:am working on|have completed|have finished) (?:a |my |the )?project called\s+.+",
            r"i am building\s+.+",
            r"i am developing\s+.+",
        ),
        "INTEREST": (r"i am interested in\s+.+",),
    }

    UNSAFE_PATTERNS = (
        r"\bif\b",
        r"\bsuppose\b",
        r"\bimagine\b",
        r"\bpretend\b",
        r"\bfor example\b",
        r"\bhypothetically\b",
        r"\bbut\b",
        r"\bhowever\b",
        r"\balthough\b",
        r"\band\b",
    )

    @classmethod
    def extract(cls, user_message: str) -> dict | None:

        if not isinstance(user_message, str):
            return None

        message = " ".join(user_message.split())

        if not message:
            return None

        # Avoid directly extracting quoted statements.
        if any(char in message for char in ('"', "“", "”", "`")):
            return None

        # Remove an explicit memory instruction.
        message = re.sub(
            r"^remember that\s+",
            "",
            message,
            flags=re.IGNORECASE,
        ).strip()

        if name := introduction(message):
            return {
                "should_store": True,
                "content": f"My name is {name}.",
                "memory_type": "FACT",
                "importance_score": 0.5,
            }

        # Handle a recall question followed by a new fact.
        message = re.sub(
            r"^what is my preference\?\s*",
            "",
            message,
            flags=re.IGNORECASE,
        ).strip()

        # Only handle straightforward single statements.
        if re.search(r"[.!?;]", message.rstrip(".")):
            return None

        if any(
            re.search(pattern, message, re.IGNORECASE)
            for pattern in cls.UNSAFE_PATTERNS
        ):
            return None

        for memory_type, patterns in cls.PATTERNS.items():
            for pattern in patterns:
                if re.fullmatch(
                    pattern,
                    message.rstrip("."),
                    flags=re.IGNORECASE,
                ):
                    content = message.rstrip(".")
                    content = content[0].upper() + content[1:]
                    content += "."

                    return {
                        "should_store": True,
                        "content": content,
                        "memory_type": memory_type,
                        "importance_score": 0.5,
                    }

        # No confident match. Use the LLM fallback.
        return None
