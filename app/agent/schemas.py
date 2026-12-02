from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ToolContext:
    user_id: int
    query: str

    document_id: Optional[int] = None
    conversation_id: Optional[int] = None

    top_k: int = 5

    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResult:
    tool_name: str
    success: bool

    data: Any = None
    error: Optional[str] = None

    metadata: dict[str, Any] = field(default_factory=dict)
    execution_time_ms: float = 0.0


@dataclass
class PlanStep:
    tool_name: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentPlan:
    steps: list[PlanStep]

@dataclass
class ToolExecutionLog:
    tool_name: str
    success: bool
    execution_time_ms: float
    metadata: dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None