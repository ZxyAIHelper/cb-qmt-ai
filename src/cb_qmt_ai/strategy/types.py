from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping


@dataclass(frozen=True)
class StrategyDefinition:
    strategy_id: str
    name: str
    style_tag: str
    portfolio_size: int
    min_amount: float
    min_listing_age_days: int | None = None
    exclude_redeem: bool = True
    factor_weights: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "factor_weights", MappingProxyType(dict(self.factor_weights)))
