class ContextService:
    """
    Builds LLM-ready context from retrieved document chunks.
    """

    def build_context(self, chunks: list[dict]) -> str:
        if not chunks:
            return ""

        context_parts = []

        for index, chunk in enumerate(chunks, start=1):
            context_parts.append(
                f"[Source {index}: {chunk['filename']}]\n"
                f"{chunk['content']}"
            )

        return "\n\n".join(context_parts)