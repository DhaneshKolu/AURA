import re

from app.services.memory_intent import MemoryIntentService


class MemoryEligibilityService:

    TRIVIAL_MESSAGES = frozenset({
        "hi",
        "hello",
        "hey",
        "good morning",
        "good afternoon",
        "good evening",
        "good night",
        "bye",
        "goodbye",
        "thanks",
        "thank you",
        "thank you so much",
        "okay",
        "ok",
        "sure",
        "yes",
        "no",
        "done",
        "great",
        "cool",
        "nice",
        "alright",
        "understood",
        "got it",
        "how are you",
    })

    RECALL_QUERIES = frozenset({
        "what is my preference",
        "what are my preferences",
        "what do i prefer",
        "what do i like",
        "what is my goal",
        "what are my goals",
        "what is my career goal",
        "what are my interests",
        "what are my skills",
        "what do you know about me",
        "what do you remember about me",
        "do you know me",
        "where do i live",
        "what is my name",
        "tell me about myself",
    })

    @classmethod
    def should_process(cls, user_message: str) -> bool:

        if not user_message or not user_message.strip():
            return False

        normalized = user_message.casefold().strip()

        normalized = re.sub(
            r"[.!?,]+$",
            "",
            normalized,
        ).strip()

        normalized = re.sub(r"\s+", " ", normalized)

        # Skip trivial messages.
        if normalized in cls.TRIVIAL_MESSAGES:
            return False

        # Skip explicit recall-only queries.
        if normalized in cls.RECALL_QUERIES:
            return False

        # Keep mixed questions with a new assertion eligible for extraction.
        if (
            normalized.startswith(("what ", "which ", "where ", "do you remember "))
            and not re.search(r"[.!?;]", normalized)
            and not re.search(r"\b(?:and|but|because|since|that|now) (?:i|my)\b|,|\bi (?:now|also|no longer)\b", normalized)
            and (MemoryIntentService.category(normalized) or normalized.startswith("do you remember "))
        ):
            return False

        # Skip known learning recall questions.
        for phrase in MemoryIntentService.LEARNING_QUERIES:

            if normalized in {
                phrase,
                f"do you remember {phrase}",
            }:
                return False

        # Preserve potentially valuable personal information.
        return True