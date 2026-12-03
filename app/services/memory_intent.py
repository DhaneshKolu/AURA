class MemoryIntentService:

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

        normalized = " ".join(
            query.casefold().split()
        )

        return any(
            phrase in normalized
            for phrase in cls.LEARNING_QUERIES
        )