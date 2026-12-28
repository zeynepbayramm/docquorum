"""Ways to turn several extractions into one answer."""

from docquorum.aggregation.base import Aggregate, Strategy
from docquorum.aggregation.strategies import aggregate

__all__ = ["Aggregate", "Strategy", "aggregate"]
