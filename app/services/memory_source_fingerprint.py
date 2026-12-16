
import hashlib
import json


class MemorySourceFingerprint:

    @staticmethod
    def generate(
        content: str,
        memory_type: str,
    ) -> str:

        if (
            not isinstance(content, str)
            or not content.strip()
        ):
            raise ValueError(
                "Invalid memory content"
            )

        if (
            not isinstance(memory_type, str)
            or not memory_type.strip()
        ):
            raise ValueError(
                "Invalid memory type"
            )

        payload = json.dumps(
            [memory_type, content],
            ensure_ascii=False,
            separators=(",", ":"),
        )

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    @classmethod
    def from_memory(cls, memory) -> str:

        return cls.generate(
            content=memory.content,
            memory_type=memory.memory_type,
        )
