from __future__ import annotations

import pandas as pd


def _rank_series(series: pd.Series, ascending: bool) -> pd.Series:
    if series.nunique(dropna=False) <= 1:
        return pd.Series([0.5] * len(series), index=series.index, dtype=float)
    return series.rank(method="average", ascending=ascending, pct=True).astype(float)


def score_candidates(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column, default in {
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
        "avg_volume_20d": result.get("amount", 0.0),
        "remaining_size": 0.0,
        "listing_age_days": 0.0,
    }.items():
        if column not in result.columns:
            result[column] = default
    result["score"] = (
        0.28 * _rank_series(result["double_low"], ascending=True)
        + 0.18 * _rank_series(result["convert_premium_rate"], ascending=True)
        + 0.12 * _rank_series(result["price_to_conversion"], ascending=True)
        + 0.08 * _rank_series(result["bond_momentum_20d"], ascending=False)
        + 0.05 * _rank_series(result["bond_momentum_60d"], ascending=False)
        + 0.05 * _rank_series(result["stock_momentum_20d"], ascending=False)
        + 0.06 * _rank_series(result["volatility_20d"], ascending=True)
        + 0.04 * _rank_series(result["max_drawdown_60d"], ascending=True)
        + 0.03 * _rank_series(result["price_percentile_60d"], ascending=True)
        + 0.03 * _rank_series(result["rsi_14"], ascending=True)
        + 0.03 * _rank_series(result["pure_bond_premium_rate"], ascending=True)
        + 0.05 * _rank_series(result["avg_volume_20d"], ascending=False)
        + 0.02 * _rank_series(result["remaining_size"], ascending=False)
        + 0.01 * _rank_series(result["listing_age_days"], ascending=False)
    )
    return result
