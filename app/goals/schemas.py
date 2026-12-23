from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Topic = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Score = Annotated[int, Field(ge=0, le=100, strict=True)]
Minutes = Annotated[int, Field(ge=10, le=720, strict=True)]


class GoalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=180)
    topics: list[Topic] = Field(default_factory=list, max_length=30)
    minutes: Minutes = 45
    days: int = Field(default=7, ge=1, le=30)
    deadline: date | None = None
    target: Score | None = None

    @field_validator("topics")
    @classmethod
    def distinct(cls, topics):
        if len({t.casefold() for t in topics}) != len(topics):
            raise ValueError("Enter each topic once.")
        return topics


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    action: Literal[
        "done", "undo", "miss", "revise", "score", "pause", "resume", "archive"
    ]
    session_id: int | None = Field(default=None, ge=1)
    minutes: Minutes | None = None
    deadline: date | None = None
    target: Score | None = None
    score: Score | None = None
    weak: Topic | None = None


class Answer(BaseModel):
    version: int = Field(ge=0)
    action: Literal["answer", "retry", "restart"]
    index: int | None = Field(default=None, ge=0)
    choice: str = Field(default="", max_length=1000)
