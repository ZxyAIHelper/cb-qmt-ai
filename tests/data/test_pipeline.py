import pandas as pd

from cb_qmt_ai.data.pipeline import build_rolling_signal_frame, prepare_candidates


def test_prepare_candidates_returns_ranked_dataframe() -> None:
    merged = pd.DataFrame(
        [
            {
                "symbol": "110001",
                "cb_close": 105.0,
                "convert_premium_rate": 20.0,
                "stock_momentum_5d": 0.03,
                "amount": 5_000_000,
                "redeem_status": "正常",
            }
        ]
    )

    result = prepare_candidates(merged, min_amount=1_000_000, top_n=1)

    assert result["symbol"].tolist() == ["110001"]


def test_build_rolling_signal_frame_generates_multi_date_signals() -> None:
    snapshot = pd.DataFrame(
        [
            {
                "symbol": "110001",
                "bond_name": "A",
                "stock_symbol": "000001",
                "convert_premium_rate": 10.0,
                "transfer_value": 100.0,
                "amount": 5_000_000,
                "remaining_size": 8.0,
                "listing_date": "2024-01-01",
                "redeem_status": "正常",
            },
            {
                "symbol": "110002",
                "bond_name": "B",
                "stock_symbol": "000002",
                "convert_premium_rate": 15.0,
                "transfer_value": 100.0,
                "amount": 3_000_000,
                "remaining_size": 6.0,
                "listing_date": "2024-01-01",
                "redeem_status": "正常",
            },
        ]
    )
    histories = {
        "110001": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
                "close": [100.0, 102.0, 103.0, 104.0],
                "volume": [1_000_000, 1_100_000, 1_200_000, 1_300_000],
            }
        ),
        "110002": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
                "close": [100.0, 99.0, 98.0, 97.0],
                "volume": [900_000, 850_000, 800_000, 750_000],
            }
        ),
    }
    stock_histories = {
        "000001": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
                "close": [10.0, 10.3, 10.5, 10.8],
                "volume": [10_000_000, 10_100_000, 10_200_000, 10_300_000],
            }
        ),
        "000002": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
                "close": [20.0, 19.8, 19.5, 19.2],
                "volume": [8_000_000, 7_900_000, 7_800_000, 7_700_000],
            }
        ),
    }

    signals, latest = build_rolling_signal_frame(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        min_amount=1_000_000,
        top_n=1,
        warmup_days=1,
    )

    assert signals["date"].nunique() == 2
    assert latest["symbol"].tolist() == ["110001"]
    assert "stock_momentum_20d" in signals.columns
