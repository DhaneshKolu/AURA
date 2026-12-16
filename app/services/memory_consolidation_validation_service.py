
import re

from app.services.memory_consolidation_eligibility_service import (
    MemoryConsolidationEligibilityService,
)

from app.services.memory_source_fingerprint import (
    MemorySourceFingerprint,
)


class MemoryConsolidationValidationService:

    VALIDATION_METHOD = "STRUCTURED_VALIDATION_V1"

    SOURCE_PATTERN = re.compile(
        r"I am "
        r"(?P<currently>currently )?"
        r"(?P<activity>learning|studying) "
        r"(?P<topic>[\w-]+)"
        r"(?: for (?P<purpose>[\w-]+"
        r"(?: [\w-]+){0,7}))?"
    )

    OUTPUT_PATTERN = re.compile(
        r"I am "
        r"(?P<currently>currently )?"
        r"(?P<activity>learning|studying) "
        r"(?P<topic>[\w-]+)"
        r"(?: for (?P<purposes>.+))?"
    )

    PURPOSE_PATTERN = re.compile(
        r"[\w-]+(?: [\w-]+){0,7}"
    )

    # =============================================
    # SOURCE PARSING
    # =============================================

    @classmethod
    def parse_source(cls, content):

        if not isinstance(content, str):
            return None

        normalized = (
            MemoryConsolidationEligibilityService
            .normalize(content)
        )

        match = cls.SOURCE_PATTERN.fullmatch(
            normalized
        )

        if match is None:
            return None

        return {
            "topic": match.group("topic"),
            "activity": match.group("activity"),
            "currently": bool(
                match.group("currently")
            ),
            "purpose": match.group("purpose"),
        }

    # =============================================
    # INDEPENDENT OUTPUT PARSING
    # =============================================

    @classmethod
    def parse_output(cls, content):

        if not isinstance(content, str):
            return None

        content = content.strip()

        if not content.endswith("."):
            return None

        content = content[:-1]

        match = cls.OUTPUT_PATTERN.fullmatch(
            content
        )

        if match is None:
            return None

        purposes_text = match.group(
            "purposes"
        )

        purposes = []

        if purposes_text:

            purposes = re.split(
                r", and | and |, ",
                purposes_text,
            )

            for purpose in purposes:

                if not cls.PURPOSE_PATTERN.fullmatch(
                    purpose
                ):
                    return None

                if (
                    MemoryConsolidationEligibilityService
                    .UNSAFE_PATTERN.search(purpose)
                ):
                    return None

            if len(purposes) != len(set(purposes)):
                return None

        return {
            "topic": match.group("topic"),
            "activity": match.group("activity"),
            "currently": bool(
                match.group("currently")
            ),
            "purposes": purposes,
        }

    # =============================================
    # STRUCTURED ASSERTION REPRESENTATION
    # =============================================

    @staticmethod
    def source_assertions(parsed):

        topic = parsed["topic"]

        activity = parsed["activity"]

        purpose = parsed["purpose"]

        assertions = {
            ("ACTIVITY", activity, topic)
        }

        if purpose is not None:

            assertions.add(
                ("PURPOSE", activity, topic, purpose)
            )

        if parsed["currently"]:

            assertions.add(
                ("CURRENT_ACTIVITY", activity, topic)
            )

            if purpose is not None:

                assertions.add(
                    (
                        "CURRENT_PURPOSE",
                        activity,
                        topic,
                        purpose,
                    )
                )

        return assertions

    @classmethod
    def output_assertions(cls, parsed):

        purposes = parsed["purposes"]

        assertions = set()

        if not purposes:

            return cls.source_assertions({
                "topic": parsed["topic"],
                "activity": parsed["activity"],
                "currently": parsed["currently"],
                "purpose": None,
            })

        for purpose in purposes:

            assertions.update(
                cls.source_assertions({
                    "topic": parsed["topic"],
                    "activity": parsed["activity"],
                    "currently": parsed["currently"],
                    "purpose": purpose,
                })
            )

        return assertions

    # =============================================
    # STANDARD REJECTION RESPONSE
    # =============================================

    @classmethod
    def reject(cls, reason):

        return {
            "valid": False,
            "reason": reason,
            "preservation_rate": None,
            "unsupported_information_rate": None,
            "missing_assertions": [],
            "unsupported_assertions": [],
            "validation_method": cls.VALIDATION_METHOD,
        }

    # =============================================
    # MAIN VALIDATION PIPELINE
    # =============================================

    @classmethod
    def validate(
        cls,
        user_id: int,
        memories: list,
        generated: dict,
    ):

        # 1. Validate generation result

        if not isinstance(generated, dict):

            return cls.reject(
                "INVALID_GENERATION_RESULT"
            )

        if generated.get("success") is not True:

            return cls.reject(
                "GENERATION_NOT_SUCCESSFUL"
            )

        # 2. Revalidate original sources

        eligibility = (
            MemoryConsolidationEligibilityService
            .evaluate(
                user_id=user_id,
                memories=memories,
            )
        )

        if not eligibility["eligible"]:

            return cls.reject(
                eligibility["reason"]
            )

        # 3. Verify source identity

        if (
            generated.get("source_ids")
            != eligibility["source_ids"]
        ):

            return cls.reject(
                "SOURCE_ID_MISMATCH"
            )

        # 4. Verify memory category

        if (
            generated.get("memory_type")
            != eligibility["memory_type"]
        ):

            return cls.reject(
                "MEMORY_TYPE_MISMATCH"
            )

        # 5. Verify source fingerprints

        expected_hashes = {
            memory.id:
                MemorySourceFingerprint.from_memory(
                    memory
                )
            for memory in memories
        }

        if (
            generated.get("source_hashes")
            != expected_hashes
        ):

            return cls.reject(
                "SOURCE_FINGERPRINT_MISMATCH"
            )

        # 6. Extract source assertions

        source_assertions = set()

        for memory in memories:

            parsed = cls.parse_source(
                memory.content
            )

            if parsed is None:

                return cls.reject(
                    "SOURCE_PARSE_FAILED"
                )

            source_assertions.update(
                cls.source_assertions(parsed)
            )

        # 7. Parse consolidated knowledge

        parsed_output = cls.parse_output(
            generated.get("content")
        )

        if parsed_output is None:

            return cls.reject(
                "OUTPUT_PARSE_FAILED"
            )

        output_assertions = (
            cls.output_assertions(
                parsed_output
            )
        )

        # 8. Compare knowledge coverage

        preserved = (
            source_assertions
            & output_assertions
        )

        missing = (
            source_assertions
            - output_assertions
        )

        unsupported = (
            output_assertions
            - source_assertions
        )

        preservation_rate = (
            len(preserved)
            / len(source_assertions)
            * 100
        )

        unsupported_rate = (
            len(unsupported)
            / len(output_assertions)
            * 100
        )

        valid = (
            not missing
            and not unsupported
        )

        if valid:

            reason = "VALIDATION_PASSED"

        elif missing and unsupported:

            reason = "INFORMATION_MISMATCH"

        elif missing:

            reason = "INFORMATION_LOSS"

        else:

            reason = "UNSUPPORTED_INFORMATION"

        # 9. Return evaluation metrics

        return {
            "valid": valid,
            "reason": reason,
            "preservation_rate": round(
                preservation_rate,
                4,
            ),
            "unsupported_information_rate": round(
                unsupported_rate,
                4,
            ),
            "source_assertion_count": len(
                source_assertions
            ),
            "output_assertion_count": len(
                output_assertions
            ),
            "preserved_assertion_count": len(
                preserved
            ),
            "missing_assertions": sorted(
                missing
            ),
            "unsupported_assertions": sorted(
                unsupported
            ),
            "validation_method": cls.VALIDATION_METHOD,
        }
