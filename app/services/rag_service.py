from sqlalchemy.orm import Session

from app.services.context_service import ContextService
from app.services.llm_service import LLMService
from app.services.memory_service import MemoryService
from app.services.prompt_builder import PromptService
from app.services.retrieval_service import RetrievalService


class RAGService:
    """
    Orchestrates the Retrieval-Augmented Generation pipeline.

    Phase 5 adds persistent memory retrieval alongside
    document retrieval.
    """

    def __init__(self):
        self.retrieval_service = RetrievalService()
        self.context_service = ContextService()
        self.prompt_service = PromptService()
        self.llm_service = LLMService()

    def answer(
        self,
        db: Session,
        question: str,
        user_id: int,
        document_id: int | None = None,
        top_k: int = 5,
    ):
        """
        Retrieve relevant document chunks and user memories,
        combine them into context, and generate an answer.
        """

        # =====================================================
        # 1. RETRIEVE DOCUMENT CHUNKS
        # =====================================================

        chunks = self.retrieval_service.search(
            db=db,
            query=question,
            user_id=user_id,
            document_id=document_id,
            top_k=top_k,
        )

        # =====================================================
        # 2. RETRIEVE USER MEMORIES
        # =====================================================

        memory_service = MemoryService(db)

        memories = memory_service.search_memories(
            user_id=user_id,
            query=question,
            top_k=top_k,
            track_access=True,
        )

        # =====================================================
        # 3. HANDLE NO CONTEXT
        # =====================================================

        if not chunks and not memories:

            return {
                "answer": (
                    "I couldn't find that information "
                    "in your uploaded documents or "
                    "stored memories."
                ),
                "sources": [],
            }

        # =====================================================
        # 4. BUILD COMBINED CONTEXT
        # =====================================================

        context = self.context_service.build_context(
            chunks=chunks,
            memories=memories,
        )

        # =====================================================
        # 5. BUILD PROMPT
        # =====================================================

        prompt = self.prompt_service.build_prompt(
            question=question,
            context=context,
        )

        # =====================================================
        # 6. GENERATE ANSWER
        # =====================================================

        answer = self.llm_service.generate(
            prompt
        )

        # =====================================================
        # 7. RETURN RESPONSE
        # =====================================================

        return {
            "answer": answer,
            "sources": chunks,
        }