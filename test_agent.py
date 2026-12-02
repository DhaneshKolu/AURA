import asyncio

from app.agent.registry import ToolRegistry
from app.agent.schemas import ToolContext
from app.agent.tools.test_tool import TestTool


async def main():

    registry = ToolRegistry()

    registry.register(TestTool())

    print("Registered tools:")

    for tool in registry.list_tools():
        print("-", tool.name)

    context = ToolContext(
        user_id=1,
        query="Hello AURA",
    )

    tool = registry.get("test_tool")

    result = await tool.execute(context)

    print("\nResult:")
    print(result)


if __name__ == "__main__":
    asyncio.run(main())