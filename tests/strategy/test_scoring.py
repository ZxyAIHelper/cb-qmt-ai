import pandas as pd

from cb_qmt_ai.strategy.portfolio import select_portfolio


def test_select_portfolio_picks_lowest_score_rows() -> None:
    frame = pd.DataFrame(
        [
            {
                "symbol": "110001",
                "double_low": 120.0,
                "convert_premium_rate": 10.0,
                "price_to_conversion": 1.05,
                "bond_momentum_20d": 0.06,
                "volatility_20d": 0.02,
                "avg_volume_20d": 5_000_000,
                "remaining_size": 10.0,
                "listing_age_days": 200,
            },
            {
                "symbol": "110002",
                "double_low": 130.0,
                "convert_premium_rate": 18.0,
                "price_to_conversion": 1.18,
                "bond_momentum_20d": 0.01,
                "volatility_20d": 0.05,
                "avg_volume_20d": 2_000_000,
                "remaining_size": 4.0,
                "listing_age_days": 120,
            },
            {
                "symbol": "110003",
                "double_low": 118.0,
                "convert_premium_rate": 8.0,
                "price_to_conversion": 1.02,
                "bond_momentum_20d": 0.08,
                "volatility_20d": 0.015,
                "avg_volume_20d": 6_000_000,
                "remaining_size": 12.0,
                "listing_age_days": 300,
            },
        ]
    )

    result = select_portfolio(frame, top_n=2)

    assert result["symbol"].tolist() == ["110003", "110001"]
