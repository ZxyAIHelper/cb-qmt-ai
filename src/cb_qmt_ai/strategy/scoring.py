from __future__ import annotations

import pandas as pd
from typing import Mapping


DEFAULT_FACTOR_WEIGHTS: dict[str, float] = {
    "double_low": 0.28,
    "convert_premium_rate": 0.18,
    "price_to_conversion": 0.12,
    "bond_momentum_20d": 0.08,
    "bond_momentum_60d": 0.05,
    "stock_momentum_20d": 0.05,
    "volatility_20d": 0.06,
    "max_drawdown_60d": 0.04,
    "price_percentile_60d": 0.03,
    "rsi_14": 0.03,
    "pure_bond_premium_rate": 0.03,
    "avg_volume_20d": 0.05,
    "remaining_size": 0.02,
    "listing_age_days": 0.01,
}

FACTOR_DEFAULTS: dict[str, float] = {
    "double_low": 0.0,
    "convert_premium_rate": 0.0,
    "price_to_conversion": 1.0,
    "bond_momentum_5d": 0.0,
    "bond_momentum_20d": 0.0,
    "bond_momentum_60d": 0.0,
    "stock_momentum_20d": 0.0,
    "volatility_20d": 0.0,
    "max_drawdown_60d": 0.0,
    "price_percentile_60d": 0.5,
    "rsi_14": 50.0,
    "pure_bond_premium_rate": 0.0,
    "avg_volume_20d": 0.0,
    "remaining_size": 0.0,
    "listing_age_days": 0.0,
}

FACTOR_ASCENDING: dict[str, bool] = {
    "double_low": True,
    "convert_premium_rate": True,
    "price_to_conversion": True,
    "bond_momentum_20d": False,
    "bond_momentum_60d": False,
    "stock_momentum_20d": False,
    "volatility_20d": True,
    "max_drawdown_60d": True,
    "price_percentile_60d": True,
    "rsi_14": True,
    "pure_bond_premium_rate": True,
    "avg_volume_20d": False,
    "remaining_size": False,
    "listing_age_days": False,
}


def _rank_series(series: pd.Series, ascending: bool) -> pd.Series:
    if series.nunique(dropna=False) <= 1:
        return pd.Series([0.5] * len(series), index=series.index, dtype=float)
    return series.rank(method="average", ascending=ascending, pct=True).astype(float)


def score_candidates(
    frame: pd.DataFrame, factor_weights: Mapping[str, float] | None = None
) -> pd.DataFrame:
    result = frame.copy()
    for column, default in FACTOR_DEFAULTS.items():
        if column not in result.columns:
            if column == "avg_volume_20d" and "amount" in result.columns:
                result[column] = result["amount"]
            else:
                result[column] = default
        elif column == "avg_volume_20d" and "amount" in result.columns:
            result[column] = result[column].fillna(result["amount"])
        else:
            result[column] = result[column].fillna(default)
    weights = DEFAULT_FACTOR_WEIGHTS if factor_weights is None else factor_weights
    unknown_factors = sorted(set(weights) - set(DEFAULT_FACTOR_WEIGHTS))
    if unknown_factors:
        raise ValueError(f"Unknown factor names: {', '.join(unknown_factors)}")
    score = pd.Series(0.0, index=result.index, dtype=float)
    for factor_name, weight in weights.items():
        score += weight * _rank_series(
            result[factor_name], ascending=FACTOR_ASCENDING.get(factor_name, True)
        )
    result["score"] = score
    return result
