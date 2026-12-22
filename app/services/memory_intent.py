import re


class MemoryIntentService:
    @staticmethod
    def learning_topic(text: str) -> str | None:
        match = re.fullmatch(
            r"(?:i am|i['’]m) (?:currently )?(?:learning|studying) (.+)",
            " ".join(text.split()).rstrip("."), re.I,
        )
        return match[1] if match else None

    LEARNING_QUERIES = (
        "what am i currently learning",
        "what i am currently learning",
        "what am i learning",
        "what i am learning",
        "what skills am i learning",
        "what skills i am learning",
        "what am i studying",
        "what i am studying",
        "what am i currently studying",
        "what i am currently studying",
    )

    @classmethod
    def is_learning_query(cls, query: str) -> bool:

        normalized = " ".join(query.casefold().split())

        return any(phrase in normalized for phrase in cls.LEARNING_QUERIES)

    @classmethod
    def category(
        cls,
        query: str,
    ) -> str | None:

        query_lower = " ".join(query.casefold().split()).rstrip("?.!")
        if query_lower in {
            "what do you know about me",
            "what do you remember about me",
            "tell me about myself",
            "do you know me",
        }:
            return "PROFILE"

        if MemoryIntentService.is_learning_query(query):
            return "SKILL"

        categories = {
            "GOAL": [
                "career goal",
                "career goals",
                "my goal",
                "my goals",
                "what are my goals",
                "what is my goal",
            ],
            "PREFERENCE": [
                "my preferred",
                "my preference",
                "my preferences",
                "what do i prefer",
                "do i prefer",
                "what are my preferences",
                "what do i like",
            ],
            "INTEREST": [
                "my interests",
                "what am i interested in",
                "what are my interests",
                "things i am interested in",
            ],
            "PROJECT": [
                "my projects",
                "my project",
                "what projects am i working on",
                "what project am i working on",
                "projects i am working on",
            ],
            "SKILL": [
                "my skills",
                "what skills do i have",
                "what are my skills",
                "what can i do with my skills",
                "technologies i know",
            ],
            "FACT": [
                "facts about me",
                "what do you know about me",
                "what do you remember about me",
                "tell me about myself",
            ],
        }

        for memory_type, phrases in categories.items():
            if any(
                re.search(r"\b" + re.escape(phrase) + r"\b", query_lower)
                for phrase in phrases
            ):
                return memory_type

        return None
