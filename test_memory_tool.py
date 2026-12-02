import asyncio

from app.agent.schemas import ToolContext
from app.agent.tools.memory_search import MemorySearchTool
from app.database.session import SessionLocal


async def main():

    db = SessionLocal()

    try:
        tool = MemorySearchTool()

        context = ToolContext(
            user_id=1,
            query="What is my career goal?",
            top_k=5,
            metadata={
                "db": db,
            },
        )

        result = await tool.execute(context)

        print("Tool name:")
        print(result.tool_name)

        print("\nSuccess:")
        print(result.success)

        print("\nMetadata:")
        print(result.metadata)

        print("\nResults:")

        for item in result.data or []:
            print("--------------------------------")
            print("ID:", item["id"])
            print("Content:", item["content"])
            print("Type:", item["memory_type"])
            print("Importance:", item["importance_score"])
            print("Access count:", item["access_count"])
            print("Score:", item["score"])

        if result.error:
            print("\nError:")
            print(result.error)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())