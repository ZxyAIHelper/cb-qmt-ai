import pandas as pd

from cb_qmt_ai.strategy.factors import available_factor_columns, build_factor_frame


def test_build_factor_frame_adds_double_low_and_momentum() -> None:
    frame = pd.DataFrame(
        [
            {
                "symbol": "110001",
                "date": "2026-01-30",
                "cb_close": 105.0,
                "convert_premium_rate": 20.0,
                "transfer_value": 95.0,
                "amount": 5_000_000,
                "avg_volume_20d": 2_000_000,
                "bond_momentum_5d": 0.03,
                "bond_momentum_20d": 0.08,
                "volatility_20d": 0.02,
                "remaining_size": 8.5,
                "listing_date": "2024-01-01",
            }
        ]
    )

    result = build_factor_frame(frame)

    assert result.loc[0, "double_low"] == 125.0
    assert round(result.loc[0, "price_to_conversion"], 6) == round(105.0 / 95.0, 6)
    assert result.loc[0, "listing_age_days"] > 300
    assert result.loc[0, "bond_momentum_20d"] == 0.08


def test_available_factor_columns_lists_expanded_factor_set() -> None:
    factor_columns = set(available_factor_columns())

    assert {
        "double_low",
        "price_to_conversion",
        "listing_age_days",
        "bond_momentum_20d",
        "bond_momentum_60d",
        "stock_momentum_20d",
        "volatility_20d",
        "max_drawdown_60d",
        "price_percentile_60d",
        "rsi_14",
    }.issubset(factor_columns)
