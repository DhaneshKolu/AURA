import asyncio

from app.agent.schemas import ToolContext
from app.agent.tools.document_search import DocumentSearchTool
from app.agent.tools.summarization import SummarizationTool
from app.database.session import SessionLocal


async def main():

    db = SessionLocal()

    try:
        # -----------------------------------------
        # STEP 1: DOCUMENT SEARCH
        # -----------------------------------------

        search_tool = DocumentSearchTool()

        search_context = ToolContext(
            user_id=1,
            query="What is AURA?",
            top_k=5,
            metadata={
                "db": db,
            },
        )

        search_result = await search_tool.execute(
            search_context
        )

        print("DOCUMENT SEARCH")
        print("================")

        print("Success:", search_result.success)
        print("Results:", search_result.metadata)

        if not search_result.success:
            print("Error:", search_result.error)
            return

        # -----------------------------------------
        # STEP 2: SUMMARIZATION
        # -----------------------------------------

        summarization_tool = SummarizationTool()

        summary_context = ToolContext(
            user_id=1,
            query="Summarize the retrieved information about AURA.",
            metadata={
                "chunks": search_result.data,
            },
        )

        summary_result = await summarization_tool.execute(
            summary_context
        )

        print("\n\nSUMMARIZATION")
        print("================")

        print("Success:", summary_result.success)
        print("Metadata:", summary_result.metadata)

        if summary_result.success:
            print("\nSummary:")
            print(summary_result.data["summary"])
        else:
            print("\nError:")
            print(summary_result.error)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())