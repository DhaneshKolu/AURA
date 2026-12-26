import asyncio

from sqlalchemy.orm import Session

from app.agent.base import AgentTool
from app.agent.schemas import ToolContext, ToolResult
from app.services.conversation_intents import literal_topic
from app.services.retrieval_service import RetrievalService


class DocumentSearchTool(AgentTool):
    @property
    def name(self) -> str:
        return "document_search"

    @property
    def description(self) -> str:
        return "Search the user's uploaded documents for relevant information."

    async def execute(
        self,
        context: ToolContext,
    ) -> ToolResult:

        return await asyncio.to_thread(self._search, context)

    def _search(self, context):
        try:
            db: Session = context.metadata["db"]

            retrieval_service = RetrievalService()

            retrieval_mode = context.metadata.get(
                "retrieval_mode",
                "semantic",
            )

            if retrieval_mode == "general":
                results = retrieval_service.get_all_user_chunks(
                    db=db,
                    user_id=context.user_id,
                    document_id=context.document_id,
                )

            else:
                subject = context.metadata.get("topic_query")
                results = retrieval_service.search(
                    db=db,
                    query=subject or context.query,
                    user_id=context.user_id,
                    document_id=context.document_id,
                    top_k=context.top_k,
                    query_vector=context.metadata.get("query_vector"),
                )

                if (
                    not results
                    and context.document_id
                    and (topic := subject or literal_topic(context.query))
                    and 2 <= len(topic) <= 70
                ):
                    results = retrieval_service.literal_passages(
                        db, context.user_id, context.document_id, topic, context.top_k
                    )
                    if results:
                        retrieval_mode = "literal"

            return ToolResult(
                tool_name=self.name,
                success=True,
                data=results,
                metadata={
                    "result_count": len(results),
                    "method": "literal" if retrieval_mode == "literal" else None,
                    "retrieval_mode": retrieval_mode,
                },
            )

        except Exception as e:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
            )
