import asyncio

from app.agent.executor import AgentExecutor
from app.agent.planner import AgentPlanner
from app.agent.registry import ToolRegistry
from app.agent.schemas import ToolContext

from app.agent.tools.document_search import DocumentSearchTool
from app.agent.tools.summarization import SummarizationTool


async def main():

    # -----------------------------
    # 1. Create tool registry
    # -----------------------------

    registry = ToolRegistry()

    registry.register(
        DocumentSearchTool()
    )

    registry.register(
        SummarizationTool()
    )


    # -----------------------------
    # 2. Create planner
    # -----------------------------

    planner = AgentPlanner()


    # -----------------------------
    # 3. User query
    # -----------------------------

    query = "Summarize information about AURA"


    # -----------------------------
    # 4. Create plan
    # -----------------------------

    plan = planner.plan(query)

    print()
    print("PLAN")
    print("====")

    for step in plan.steps:
        print(f"-> {step.tool_name}")


    # -----------------------------
    # 5. Create database session
    # -----------------------------

    from app.database.session import SessionLocal

    db = SessionLocal()


    try:

        # -----------------------------
        # 6. Create tool context
        # -----------------------------

        context = ToolContext(
            user_id=1,
            query=query,
            top_k=5,
            metadata={
                "db": db,
            },
        )


        # -----------------------------
        # 7. Execute agent plan
        # -----------------------------

        executor = AgentExecutor(
            registry
        )

        results = await executor.execute(
            plan=plan,
            context=context,
        )


        # -----------------------------
        # 8. Print tool results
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
                f"Metadata: {result.metadata}"
            )

            if not result.success:

                print(
                    f"Error: {result.error}"
                )


        # -----------------------------
        # 9. Print execution logs
        # -----------------------------

        print()
        print("EXECUTION LOGS")
        print("==============")

        execution_logs = context.metadata.get(
            "execution_logs",
            []
        )

        for log in execution_logs:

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
                f"Metadata: {log.metadata}"
            )

            if log.error:
                print(
                    f"Error: {log.error}"
                )


        # -----------------------------
        # 10. Print final result
        # -----------------------------

        print()
        print("FINAL RESULT")
        print("============")

        if results and results[-1].success:

            final_result = results[-1].data

            if isinstance(final_result, dict):

                if "summary" in final_result:
                    print(
                        final_result["summary"]
                    )

                elif "answer" in final_result:
                    print(
                        final_result["answer"]
                    )

                else:
                    print(final_result)

            else:
                print(final_result)

        else:

            print(
                "Agent execution failed."
            )


    finally:

        db.close()


if __name__ == "__main__":
    asyncio.run(main())