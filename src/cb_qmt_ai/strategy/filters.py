from __future__ import annotations

import pandas as pd


def apply_basic_filters(frame: pd.DataFrame, min_amount: float) -> pd.DataFrame:
    result = frame.copy()
    result = result[result["amount"] >= min_amount]
    result = result[~result["redeem_status"].fillna("").str.contains("强赎")]
    if "listing_age_days" in result.columns:
        result = result[result["listing_age_days"].fillna(0) >= 60]
    return result.reset_index(drop=True)
