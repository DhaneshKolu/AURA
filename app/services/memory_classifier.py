import re


class MemoryClassifier:

    CATEGORY_PATTERNS = {

        "GOAL": (
            r"\bmy (?:career )?goal is\b",
            r"\bmy (?:career )?aim is\b",
            r"\bi aim to\b",
            r"\bi aspire to\b",
            r"\bi want to become\b",
        ),

        "PREFERENCE": (
            r"\bi (?:now )?prefer\b",
            r"\bi no longer prefer\b",
            r"\bi like\b",
            r"\bi dislike\b",
            r"\bmy preference is\b",
            r"\bmy favorite\b",
            r"\bmy favourite\b",
        ),

        "SKILL": (
            r"\bi am (?:currently )?learning\b",
            r"\bi am (?:currently )?studying\b",
            r"\bi am (?:currently )?practicing\b",
            r"\bi am skilled in\b",
        ),

        "PROJECT": (
            r"\bi am building\b",
            r"\bi am developing\b",
            r"\bmy project is\b",
        ),

        "INTEREST": (
            r"\bi am interested in\b",
            r"\bi have an interest in\b",
        ),
    }

    @classmethod
    def classify(
        cls,
        content: str,
        predicted_type: str,
    ) -> str:

        normalized = " ".join(
            content.casefold().split()
        )

        matches = set()

        for category, patterns in (
            cls.CATEGORY_PATTERNS.items()
        ):

            for pattern in patterns:

                if re.search(pattern, normalized):

                    matches.add(category)
                    break

        # Override only when one category is detected.
        if len(matches) == 1:
            return next(iter(matches))

        # Preserve LLM classification when ambiguous.
        return predicted_type