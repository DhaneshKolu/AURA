import asyncio

from app.agent.executor import AgentExecutor
from app.agent.registry import ToolRegistry
from app.agent.schemas import (
    AgentPlan,
    PlanStep,
    ToolContext,
)
from app.agent.tools.failing_tool import FailingTool
from app.agent.tools.summarization import SummarizationTool


async def main():

    # -----------------------------
    # 1. Create registry
    # -----------------------------

    registry = ToolRegistry()

    registry.register(
        FailingTool()
    )

    registry.register(
        SummarizationTool()
    )


    # -----------------------------
    # 2. Create plan
    # -----------------------------

    plan = AgentPlan(
        steps=[
            PlanStep(
                tool_name="failing_tool"
            ),
            PlanStep(
                tool_name="summarize"
            ),
        ]
    )


    print()
    print("PLAN")
    print("====")

    for step in plan.steps:
        print(
            f"-> {step.tool_name}"
        )


    # -----------------------------
    # 3. Create context
    # -----------------------------

    context = ToolContext(
        user_id=1,
        query="Test failure handling",
    )


    # -----------------------------
    # 4. Execute
    # -----------------------------

    executor = AgentExecutor(
        registry
    )

    results = await executor.execute(
        plan=plan,
        context=context,
    )


    # -----------------------------
    # 5. Print results
    # -----------------------------

    print()
    print("EXECUTION")
    print("=========")

    for result in results:

        print()
        print(
            f"Tool: {result.tool_name}"
        )

        print(
            f"Success: {result.success}"
        )

        print(
            f"Execution time: "
            f"{result.execution_time_ms:.2f} ms"
        )

        print(
            f"Error: {result.error}"
        )


    # -----------------------------
    # 6. Print execution logs
    # -----------------------------

    print()
    print("EXECUTION LOGS")
    print("==============")

    for log in context.metadata.get(
        "execution_logs",
        []
    ):

        print()
        print(
            f"Tool: {log.tool_name}"
        )

        print(
            f"Success: {log.success}"
        )

        print(
            f"Execution time: "
            f"{log.execution_time_ms:.2f} ms"
        )

        print(
            f"Error: {log.error}"
        )


if __name__ == "__main__":
    asyncio.run(main())