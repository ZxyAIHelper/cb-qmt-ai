from __future__ import annotations

import pandas as pd


def build_strategy_recommendations(metrics: pd.DataFrame) -> pd.DataFrame:
    ranked = metrics.copy()
    if ranked.empty:
        ranked["recommendation_score"] = pd.Series(dtype=float)
        return ranked
    ranked = ranked[ranked["max_drawdown"] >= -0.30].copy()

    ranked["recommendation_score"] = (
        0.30 * ranked["annualized_return"].rank(pct=True, ascending=True)
        + 0.20 * ranked["max_drawdown"].rank(pct=True, ascending=True)
        + 0.15 * ranked["annualized_volatility"].rank(pct=True, ascending=False)
        + 0.20 * ranked["recent_3m_return"].rank(pct=True, ascending=True)
        + 0.15 * ranked["recent_6m_return"].rank(pct=True, ascending=True)
    )

    return ranked.sort_values("recommendation_score", ascending=False).reset_index(drop=True)
