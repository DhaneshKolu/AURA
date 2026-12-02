import asyncio

from app.agent.schemas import ToolContext
from app.agent.tools.document_search import DocumentSearchTool
from app.database.session import SessionLocal


async def main():

    db = SessionLocal()

    try:
        tool = DocumentSearchTool()

        context = ToolContext(
            user_id=1,
            query="What is AURA?",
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
            print("Document:", item["filename"])
            print("Score:", item["score"])
            print("Content:", item["content"])

        if result.error:
            print("\nError:")
            print(result.error)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())