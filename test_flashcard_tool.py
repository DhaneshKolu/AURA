import asyncio

from app.agent.schemas import ToolContext
from app.agent.tools.document_search import DocumentSearchTool
from app.agent.tools.flashcard import FlashcardTool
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
        # STEP 2: FLASHCARD GENERATION
        # -----------------------------------------

        flashcard_tool = FlashcardTool()

        flashcard_context = ToolContext(
            user_id=1,
            query="Create flashcards from the retrieved information.",
            metadata={
                "chunks": search_result.data,
            },
        )

        flashcard_result = await flashcard_tool.execute(
            flashcard_context
        )

        print("\n\nFLASHCARD GENERATION")
        print("====================")

        print("Success:", flashcard_result.success)
        print("Metadata:", flashcard_result.metadata)

        if flashcard_result.success:

            print("\nFlashcards:")

            for index, flashcard in enumerate(
                flashcard_result.data["flashcards"],
                start=1,
            ):
                print(f"\n{index}.")
                print("Question:", flashcard["question"])
                print("Answer:", flashcard["answer"])

        else:

            print("\nError:")
            print(flashcard_result.error)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())