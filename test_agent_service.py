import asyncio

from app.agent.service import AgentService
from app.database.session import SessionLocal


async def main():

    query = "What is AURA?"

    db = SessionLocal()

    try:

        agent = AgentService()

        result = await agent.run(
            db=db,
            user_id=1,
            query=query,
            top_k=5,
        )

        print()
        print("PLAN")
        print("====")

        for step in result["plan"].steps:
            print(
                f"-> {step.tool_name}"
            )

        print()
        print("EXECUTION")
        print("=========")

        for tool_result in result["results"]:

            print()
            print(
                f"Tool: {tool_result.tool_name}"
            )

            print(
                f"Success: "
                f"{tool_result.success}"
            )

            print(
                f"Execution time: "
                f"{tool_result.execution_time_ms:.2f} ms"
            )

            print(
                f"Metadata: "
                f"{tool_result.metadata}"
            )

            if not tool_result.success:
                print(
                    f"Error: {tool_result.error}"
                )

        print()
        print("EXECUTION LOGS")
        print("==============")

        for log in result["metadata"].get(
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
                f"Metadata: {log.metadata}"
            )

            if log.error:
                print(
                    f"Error: {log.error}"
                )

        print()
        print("FINAL RESULT")
        print("============")

        results = result["results"]

        if results:

            final_result = results[-1]

            if final_result.success:

                print(
                    final_result.data
                )

            else:

                print(
                    f"Agent failed: "
                    f"{final_result.error}"
                )

    finally:

        db.close()


if __name__ == "__main__":
    asyncio.run(main())