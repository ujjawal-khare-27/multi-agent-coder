"""Core type definitions."""

from enum import Enum, auto


class Phase(Enum):
    """Workflow phase."""

    APPROACH = "approach"
    CODE = "code"


class ApproachStatus(Enum):
    """Status within the approach phase."""

    DRAFTING = "drafting"
    REVIEWING = "reviewing"
    REFINING = "refining"
    FINALIZED = "finalized"


class CodeStatus(Enum):
    """Status within the code phase."""

    DRAFTING = "drafting"
    REVIEWING = "reviewing"
    REFINING = "refining"
    TESTING = "testing"
    FINALIZED = "finalized"
