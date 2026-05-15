from __future__ import annotations

import pandas as pd

from cb_qmt_ai.strategy.scoring import score_candidates
from cb_qmt_ai.strategy.types import StrategyDefinition


def select_portfolio(frame: pd.DataFrame, top_n: int) -> pd.DataFrame:
    scored = score_candidates(frame)
    return scored.sort_values("score").head(top_n).reset_index(drop=True)


def _filter_for_strategy(frame: pd.DataFrame, strategy: StrategyDefinition) -> pd.DataFrame:
    result = frame.copy()
    if "amount" not in result.columns:
        raise KeyError("Strategy selection requires an 'amount' column")
    result = result[result["amount"] >= strategy.min_amount]
    if strategy.exclude_redeem:
        if "redeem_status" not in result.columns:
            raise KeyError("Strategy selection requires a 'redeem_status' column")
        result = result[~result["redeem_status"].fillna("").str.contains("强赎")]
    if strategy.min_listing_age_days is not None:
        if "listing_age_days" not in result.columns:
            raise KeyError("Strategy selection requires a 'listing_age_days' column")
        result = result[result["listing_age_days"].fillna(0) >= strategy.min_listing_age_days]
    return result.reset_index(drop=True)


def select_portfolio_for_strategy(
    frame: pd.DataFrame, strategy: StrategyDefinition
) -> pd.DataFrame:
    filtered = _filter_for_strategy(frame, strategy)
    scored = score_candidates(filtered, factor_weights=strategy.factor_weights)
    selected = scored.sort_values("score").head(strategy.portfolio_size).reset_index(drop=True)
    selected["strategy_id"] = strategy.strategy_id
    selected["strategy_name"] = strategy.name
    selected["style_tag"] = strategy.style_tag
    return selected
