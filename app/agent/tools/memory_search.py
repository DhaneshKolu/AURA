
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.memory_service import MemoryService
from app.services.memory_intent import MemoryIntentService

from app.services.memory_consolidation_retrieval_service import (
    MemoryConsolidationRetrievalService,
)


logger = logging.getLogger(__name__)


class MemorySearchTool(AgentTool):

    @property
    def name(self) -> str:
        return "memory_search"

    @property
    def description(self) -> str:
        return (
            "Search the user's stored memories "
            "for relevant personal information."
        )

    def _detect_memory_type(
        self,
        query: str,
    ) -> str | None:

        query_lower = query.lower()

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
                "my preference",
                "my preferences",
                "what do i prefer",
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
                "what projects am i working on",
                "what project am i working on",
                "projects i am working on",
            ],
            "SKILL": [
                "my skills",
                "what skills do i have",
                "what are my skills",
                "what can i do",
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
                phrase in query_lower
                for phrase in phrases
            ):
                return memory_type

        return None

    def _optimize_memory_context(
        self,
        db: Session,
        user_id: int,
        data: list[dict],
    ):

        try:

            service = (
                MemoryConsolidationRetrievalService(db)
            )

            return service.optimize_context(
                user_id=user_id,
                retrieved=data,
            )

        except Exception:

            db.rollback()

            logger.exception(
                "[MEMORY SEARCH] "
                "Consolidation optimization failed "
                "| user_id=%s",
                user_id,
            )

            return data, {
                "original_count": len(data),
                "optimized_count": len(data),
                "consolidations_used": 0,
                "optimization_failed": True,
            }

    async def execute(
        self,
        context: ToolContext,
    ) -> ToolResult:

        try:

            db: Session = context.metadata["db"]

            memory_service = MemoryService(db)

            memory_type = self._detect_memory_type(
                context.query
            )

            # =====================================
            # CATEGORY-BASED MEMORY SEARCH
            # =====================================

            if memory_type is not None:

                memories = (
                    memory_service.get_user_memories_by_type(
                        user_id=context.user_id,
                        memory_type=memory_type,
                    )
                )

                data = []

                for memory in memories[:context.top_k]:

                    memory.access_count += 1

                    memory.last_accessed_at = datetime.now(
                        timezone.utc
                    )

                    data.append({
                        "id": memory.id,
                        "content": memory.content,
                        "memory_type": memory.memory_type,
                        "importance_score":
                            memory.importance_score,
                        "access_count":
                            memory.access_count,
                        "score": None,
                    })

                if data:

                    db.commit()

                data, optimization = (
                    self._optimize_memory_context(
                        db=db,
                        user_id=context.user_id,
                        data=data,
                    )
                )

                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    data=data,
                    metadata={
                        "result_count": len(data),
                        "search_mode": "memory_type",
                        "memory_type": memory_type,
                        "consolidation": optimization,
                    },
                )

            # =====================================
            # SEMANTIC MEMORY SEARCH
            # =====================================

            results = memory_service.search_memories(
                user_id=context.user_id,
                query=context.query,
                top_k=context.top_k,
                track_access=True,
            )

            data = []

            for result in results:

                memory = result["memory"]

                data.append({
                    "id": memory.id,
                    "content": memory.content,
                    "memory_type": memory.memory_type,
                    "importance_score":
                        memory.importance_score,
                    "access_count":
                        memory.access_count,
                    "score": result["score"],
                })

            data, optimization = (
                self._optimize_memory_context(
                    db=db,
                    user_id=context.user_id,
                    data=data,
                )
            )

            return ToolResult(
                tool_name=self.name,
                success=True,
                data=data,
                metadata={
                    "result_count": len(data),
                    "search_mode": "semantic",
                    "consolidation": optimization,
                },
            )

        except Exception as e:

            logger.exception(
                "[MEMORY SEARCH] Execution failed"
            )

            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
            )
