import asyncio

from app.agent.schemas import ToolContext
from app.agent.tools.generation import GenerationTool


async def main():

    tool = GenerationTool()

    context = ToolContext(
        user_id=1,
        query="Explain AURA briefly.",
        metadata={
            "prompt": (
                "Explain AURA briefly. "
                "AURA stands for Adaptive Unified Reasoning "
                "Architecture for personalized AI agents."
            ),
        },
    )

    result = await tool.execute(context)

    print("Tool name:")
    print(result.tool_name)

    print("\nSuccess:")
    print(result.success)

    print("\nResult:")
    print(result.data)

    if result.error:
        print("\nError:")
        print(result.error)


if __name__ == "__main__":
    asyncio.run(main())