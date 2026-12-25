import time
from app.core.profiler import logger
from app.agent.registry import ToolRegistry
from app.agent.schemas import (
    AgentPlan,
    ToolContext,
    ToolExecutionLog,
    ToolResult,
)

from app.services.context_service import ContextService
from app.services.prompt_builder import PromptService
from app.services.passage_ranking import prompt_passages


class AgentExecutor:
    """
    Executes the steps produced by the agent planner.
    """

    def __init__(self, registry: ToolRegistry):

        self.registry = registry

        self.context_service = ContextService()
        self.prompt_service = PromptService()

    async def execute(
        self,
        plan: AgentPlan,
        context: ToolContext,
    ) -> list[ToolResult]:

        results = []

        execution_logs = []

        for step in plan.steps:

            # -----------------------------------------
            # Apply planner metadata
            # -----------------------------------------

            context.metadata.update(
                step.metadata
            )

            # -----------------------------------------
            # Prepare generation prompt
            # -----------------------------------------

            if step.tool_name == "generate":

                chunks = context.metadata.get(
                    "chunks",
                    []
                )

                memories = context.metadata.get(
                    "memories",
                    []
                )

                passages = prompt_passages(context.query, chunks)
                if passages and not memories and not context.metadata.get("personalize"):
                    context.metadata["answer_evidence"] = passages
                combined_context = self.context_service.build_context(
                    chunks=passages,
                    memories=memories,
                )

                prompt = (
                    self.prompt_service.build_prompt(
                        question=context.query,
                        context=combined_context,
                    )
                )

                context.metadata["prompt"] = prompt

            # -----------------------------------------
            # Get tool
            # -----------------------------------------

            tool = self.registry.get(
                step.tool_name
            )

            # -----------------------------------------
            # Execute tool
            # -----------------------------------------

            start_time = time.perf_counter()

            result = await tool.execute(
                context
            )

            end_time = time.perf_counter()

            execution_time_ms = (
                end_time - start_time
            ) * 1000

            result.execution_time_ms = (
                execution_time_ms
            )
            logger.info(
                "[AGENT] tool=%s | duration=%.2f ms | success=%s",
                step.tool_name,
                execution_time_ms,
                result.success,
            )
            # -----------------------------------------
            # Create execution log
            # -----------------------------------------

            execution_log = ToolExecutionLog(
                tool_name=result.tool_name,
                success=result.success,
                execution_time_ms=execution_time_ms,
                metadata=result.metadata,
                error=result.error,
            )

            execution_logs.append(
                execution_log
            )

            results.append(result)

            # -----------------------------------------
            # Stop on failure
            # -----------------------------------------

            if not result.success:
                break

            # -----------------------------------------
            # Pass output to next tool
            # -----------------------------------------

            if step.tool_name == "document_search":

                context.metadata["chunks"] = (
                    result.data
                )

            elif step.tool_name == "memory_search":

                context.metadata["memories"] = (
                    result.data
                )

            elif step.tool_name == "summarize":

                context.metadata["summary"] = (
                    result.data
                )

            elif step.tool_name == "flashcards":

                context.metadata["flashcards"] = (
                    result.data
                )

            elif step.tool_name == "quiz":

                context.metadata["quiz"] = (
                    result.data
                )

            elif step.tool_name == "generate":

                context.metadata["answer"] = (
                    result.data
                )

        # -----------------------------------------
        # Store execution logs
        # -----------------------------------------

        context.metadata["execution_logs"] = (
            execution_logs
        )

        return results