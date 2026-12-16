
from enum import Enum


class MemoryStatus(str, Enum):

    ACTIVE = "ACTIVE"

    SUPERSEDED = "SUPERSEDED"

    CONFLICTED = "CONFLICTED"

    ARCHIVED = "ARCHIVED"


class ConsolidationStatus(str, Enum):

    PENDING = "PENDING"

    ACTIVE = "ACTIVE"

    INVALIDATED = "INVALIDATED"

    REJECTED = "REJECTED"
