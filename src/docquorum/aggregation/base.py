"""Types shared by the aggregation strategies."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class Strategy(StrEnum):
    MAJORITY = "majority"
    JUDGE = "judge"
    WEIGHTED = "weighted"


class Aggregate(BaseModel):
    strategy: Strategy
    values: dict[str, Any]
    # Between 0 and 1. Useful for ranking fields for review, not a calibrated probability.
    confidence: dict[str, float]
    calls: int = 0
    latency_seconds: float = 0.0
    tokens: int = 0
    error: str | None = None
