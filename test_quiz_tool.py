import asyncio

from app.agent.schemas import ToolContext
from app.agent.tools.document_search import DocumentSearchTool
from app.agent.tools.quiz import QuizTool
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
        # STEP 2: QUIZ GENERATION
        # -----------------------------------------

        quiz_tool = QuizTool()

        quiz_context = ToolContext(
            user_id=1,
            query="Create a quiz from the retrieved information.",
            metadata={
                "chunks": search_result.data,
            },
        )

        quiz_result = await quiz_tool.execute(
            quiz_context
        )

        print("\n\nQUIZ GENERATION")
        print("================")

        print("Success:", quiz_result.success)
        print("Metadata:", quiz_result.metadata)

        if quiz_result.success:

            print("\nQuiz:")

            for index, question in enumerate(
                quiz_result.data["quiz"],
                start=1,
            ):

                print(f"\n{index}. {question['question']}")

                for option_index, option in enumerate(
                    question["options"],
                    start=1,
                ):
                    print(
                        f"   {option_index}. {option}"
                    )

                print(
                    "Correct:",
                    question["correct_answer"],
                )

                print(
                    "Explanation:",
                    question["explanation"],
                )

        else:

            print("\nError:")
            print(quiz_result.error)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())