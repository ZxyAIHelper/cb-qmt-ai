from __future__ import annotations

from cb_qmt_ai.strategy.scoring import DEFAULT_FACTOR_WEIGHTS
from cb_qmt_ai.strategy.types import StrategyDefinition


def build_default_strategy_library() -> dict[str, StrategyDefinition]:
    return {
        "baseline_multi_factor": StrategyDefinition(
            strategy_id="baseline_multi_factor",
            name="Baseline Multi-Factor",
            style_tag="balanced",
            portfolio_size=5,
            min_amount=1_000_000,
            min_listing_age_days=60,
            factor_weights=dict(DEFAULT_FACTOR_WEIGHTS),
        ),
        "pure_double_low": StrategyDefinition(
            strategy_id="pure_double_low",
            name="Pure Double Low",
            style_tag="defensive",
            portfolio_size=5,
            min_amount=1_000_000,
            min_listing_age_days=60,
            factor_weights={
                "double_low": 0.70,
                "convert_premium_rate": 0.20,
                "avg_volume_20d": 0.10,
            },
        ),
        "double_low_momentum": StrategyDefinition(
            strategy_id="double_low_momentum",
            name="Double Low Momentum",
            style_tag="balanced",
            portfolio_size=5,
            min_amount=1_000_000,
            min_listing_age_days=60,
            factor_weights={
                "double_low": 0.35,
                "convert_premium_rate": 0.15,
                "bond_momentum_20d": 0.20,
                "stock_momentum_20d": 0.15,
                "avg_volume_20d": 0.10,
                "volatility_20d": 0.05,
            },
        ),
    }
