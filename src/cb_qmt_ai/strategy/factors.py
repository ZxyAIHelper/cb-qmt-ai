from __future__ import annotations

import pandas as pd


def build_factor_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    defaults = {
        "transfer_value": result.get("cb_close", 100.0),
        "date": pd.Timestamp.today().strftime("%Y-%m-%d"),
        "listing_date": pd.Timestamp.today().strftime("%Y-%m-%d"),
        "avg_volume_20d": result.get("amount", 0.0),
        "bond_momentum_5d": 0.0,
        "bond_momentum_20d": 0.0,
        "volatility_20d": 0.0,
        "remaining_size": 0.0,
    }
    for column, default in defaults.items():
        if column not in result.columns:
            result[column] = default
    result["double_low"] = result["cb_close"] + result["convert_premium_rate"]
    result["price_to_conversion"] = result["cb_close"] / result["transfer_value"].replace(0, pd.NA)
    result["listing_date"] = pd.to_datetime(result["listing_date"], errors="coerce")
    result["date"] = pd.to_datetime(result["date"], errors="coerce")
    result["listing_age_days"] = (result["date"] - result["listing_date"]).dt.days.fillna(0)
    result["avg_volume_20d"] = pd.to_numeric(result["avg_volume_20d"], errors="coerce").fillna(0.0)
    result["bond_momentum_5d"] = pd.to_numeric(result["bond_momentum_5d"], errors="coerce").fillna(0.0)
    result["bond_momentum_20d"] = pd.to_numeric(result["bond_momentum_20d"], errors="coerce").fillna(0.0)
    result["volatility_20d"] = pd.to_numeric(result["volatility_20d"], errors="coerce").fillna(0.0)
    result["remaining_size"] = pd.to_numeric(result["remaining_size"], errors="coerce").fillna(0.0)
    return result
