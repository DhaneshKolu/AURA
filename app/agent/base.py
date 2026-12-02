from abc import ABC, abstractmethod

from app.agent.schemas import ToolContext, ToolResult


class AgentTool(ABC):

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique name of the tool."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what the tool does."""
        pass

    @abstractmethod
    async def execute(self, context: ToolContext) -> ToolResult:
        """Execute the tool."""
        pass