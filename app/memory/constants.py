
from enum import Enum


class MemoryStatus(str, Enum):

    ACTIVE = "ACTIVE"

    SUPERSEDED = "SUPERSEDED"

    CONFLICTED = "CONFLICTED"

    ARCHIVED = "ARCHIVED"
