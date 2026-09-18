from sqlalchemy.orm import Session

from app.services.context_service import ContextService
from app.services.llm_service import LLMService
from app.services.prompt_builder import PromptService
from app.services.retrieval_service import RetrievalService


class RAGService:
    """
    Orchestrates the Retrieval-Augmented Generation pipeline.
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
        Retrieve relevant document chunks and generate
        a grounded answer using the local LLM.
        """

        # 1. Retrieve relevant chunks
        chunks = self.retrieval_service.search(
            db=db,
            query=question,
            user_id=user_id,
            document_id=document_id,
            top_k=top_k,
        )

        # 2. Handle no retrieval results
        if not chunks:
            return {
                "answer": (
                    "I couldn't find that information "
                    "in your uploaded documents."
                ),
                "sources": [],
            }

        # 3. Build context
        context = self.context_service.build_context(
            chunks
        )

        # 4. Build grounded prompt
        prompt = self.prompt_service.build_prompt(
            question=question,
            context=context,
        )

        # 5. Generate answer
        answer = self.llm_service.generate(prompt)

        return {
            "answer": answer,
            "sources": chunks,
        }