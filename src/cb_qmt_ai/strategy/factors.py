from __future__ import annotations

from collections import OrderedDict
from typing import Callable

import pandas as pd

FactorFn = Callable[[pd.DataFrame], pd.Series]


def _ensure_base_columns(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    defaults = {
        "transfer_value": result.get("cb_close", 100.0),
        "date": pd.Timestamp.today().strftime("%Y-%m-%d"),
        "listing_date": pd.Timestamp.today().strftime("%Y-%m-%d"),
        "avg_volume_20d": result.get("amount", 0.0),
        "avg_volume_5d": result.get("amount", 0.0),
        "avg_volume_60d": result.get("amount", 0.0),
        "bond_momentum_5d": 0.0,
        "bond_momentum_10d": 0.0,
        "bond_momentum_20d": 0.0,
        "bond_momentum_60d": 0.0,
        "stock_momentum_5d": 0.0,
        "stock_momentum_10d": 0.0,
        "stock_momentum_20d": 0.0,
        "stock_momentum_60d": 0.0,
        "volatility_5d": 0.0,
        "volatility_20d": 0.0,
        "volatility_60d": 0.0,
        "max_drawdown_20d": 0.0,
        "max_drawdown_60d": 0.0,
        "price_percentile_20d": 0.5,
        "price_percentile_60d": 0.5,
        "rsi_14": 50.0,
        "remaining_size": 0.0,
        "pure_bond_value": 100.0,
        "pure_bond_premium_rate": 0.0,
    }
    for column, default in defaults.items():
        if column not in result.columns:
            result[column] = default
    result["listing_date"] = pd.to_datetime(result["listing_date"], errors="coerce")
    result["date"] = pd.to_datetime(result["date"], errors="coerce")
    for column in defaults:
        if column in {"date", "listing_date"}:
            continue
        result[column] = pd.to_numeric(result[column], errors="coerce")
    return result


def _double_low(frame: pd.DataFrame) -> pd.Series:
    return frame["cb_close"] + frame["convert_premium_rate"]


def _price_to_conversion(frame: pd.DataFrame) -> pd.Series:
    return frame["cb_close"] / frame["transfer_value"].replace(0, pd.NA)


def _listing_age_days(frame: pd.DataFrame) -> pd.Series:
    return (frame["date"] - frame["listing_date"]).dt.days.fillna(0)


FACTOR_REGISTRY: "OrderedDict[str, FactorFn]" = OrderedDict(
    [
        ("double_low", _double_low),
        ("price_to_conversion", _price_to_conversion),
        ("listing_age_days", _listing_age_days),
        ("bond_momentum_5d", lambda frame: frame["bond_momentum_5d"].fillna(0.0)),
        ("bond_momentum_10d", lambda frame: frame["bond_momentum_10d"].fillna(0.0)),
        ("bond_momentum_20d", lambda frame: frame["bond_momentum_20d"].fillna(0.0)),
        ("bond_momentum_60d", lambda frame: frame["bond_momentum_60d"].fillna(0.0)),
        ("stock_momentum_5d", lambda frame: frame["stock_momentum_5d"].fillna(0.0)),
        ("stock_momentum_10d", lambda frame: frame["stock_momentum_10d"].fillna(0.0)),
        ("stock_momentum_20d", lambda frame: frame["stock_momentum_20d"].fillna(0.0)),
        ("stock_momentum_60d", lambda frame: frame["stock_momentum_60d"].fillna(0.0)),
        ("volatility_5d", lambda frame: frame["volatility_5d"].fillna(0.0)),
        ("volatility_20d", lambda frame: frame["volatility_20d"].fillna(0.0)),
        ("volatility_60d", lambda frame: frame["volatility_60d"].fillna(0.0)),
        ("avg_volume_5d", lambda frame: frame["avg_volume_5d"].fillna(0.0)),
        ("avg_volume_20d", lambda frame: frame["avg_volume_20d"].fillna(0.0)),
        ("avg_volume_60d", lambda frame: frame["avg_volume_60d"].fillna(0.0)),
        ("max_drawdown_20d", lambda frame: frame["max_drawdown_20d"].fillna(0.0)),
        ("max_drawdown_60d", lambda frame: frame["max_drawdown_60d"].fillna(0.0)),
        ("price_percentile_20d", lambda frame: frame["price_percentile_20d"].fillna(0.5)),
        ("price_percentile_60d", lambda frame: frame["price_percentile_60d"].fillna(0.5)),
        ("rsi_14", lambda frame: frame["rsi_14"].fillna(50.0)),
        ("remaining_size", lambda frame: frame["remaining_size"].fillna(0.0)),
        ("pure_bond_value", lambda frame: frame["pure_bond_value"].fillna(100.0)),
        ("pure_bond_premium_rate", lambda frame: frame["pure_bond_premium_rate"].fillna(0.0)),
    ]
)


def available_factor_columns() -> list[str]:
    return list(FACTOR_REGISTRY.keys())


def build_factor_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = _ensure_base_columns(frame)
    for name, calculator in FACTOR_REGISTRY.items():
        result[name] = calculator(result)
    return result
