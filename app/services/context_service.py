class ContextService:
    """
    Builds LLM-ready context from retrieved document chunks
    and persistent user memories.
    """

    def build_context(
        self,
        chunks: list[dict] | None = None,
        memories: list[dict] | None = None,
    ) -> str:

        chunks = chunks or []
        memories = memories or []

        context_parts = []

        # =====================================================
        # DOCUMENT CONTEXT
        # =====================================================

        if chunks:

            document_parts = []

            for index, chunk in enumerate(
                chunks,
                start=1,
            ):

                document_parts.append(
                    f"[Source {index}: "
                    f"{chunk['filename']}]\n"
                    f"{chunk['content']}"
                )

            context_parts.append(
                "DOCUMENT CONTEXT:\n\n"
                + "\n\n".join(
                    document_parts
                )
            )

        # =====================================================
        # USER MEMORY CONTEXT
        # =====================================================

        if memories:

            memory_parts = []

            for memory in memories:

                # -------------------------------------------------
                # Phase 6 MemorySearchTool format
                # -------------------------------------------------

                content = memory.get(
                    "content"
                )

                if content:

                    memory_parts.append(
                        f"- {content}"
                    )

                    continue

                # -------------------------------------------------
                # Existing MemoryService format
                #
                # Used by the Phase 5 RAG pipeline.
                # -------------------------------------------------

                memory_data = memory.get(
                    "memory"
                )

                if memory_data is not None:

                    memory_parts.append(
                        f"- {memory_data.content}"
                    )

            if memory_parts:

                context_parts.append(
                    "USER MEMORY:\n\n"
                    + "\n".join(
                        memory_parts
                    )
                )

        # =====================================================
        # FINAL CONTEXT
        # =====================================================

        return "\n\n".join(
            context_parts
        )