import pandas as pd
import pytest
import warnings

import cb_qmt_ai.data.pipeline as pipeline_module
from cb_qmt_ai.data.pipeline import (
    build_multi_strategy_signal_frames,
    build_rolling_signal_frame,
    prepare_candidates,
)
from cb_qmt_ai.strategy.library import build_default_strategy_library
from cb_qmt_ai.strategy.scoring import DEFAULT_FACTOR_WEIGHTS
from cb_qmt_ai.strategy.types import StrategyDefinition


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


def test_build_multi_strategy_signal_frames_returns_one_result_per_strategy() -> None:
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
    strategies = build_default_strategy_library()

    outputs = build_multi_strategy_signal_frames(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        strategies=strategies,
        warmup_days=1,
    )

    assert set(outputs) == set(strategies)
    for strategy_id, strategy in strategies.items():
        signals = outputs[strategy_id]["signals"]
        latest = outputs[strategy_id]["latest_selection"]

        assert signals["strategy_id"].eq(strategy_id).all()
        assert signals["strategy_name"].eq(strategy.name).all()
        assert signals["style_tag"].eq(strategy.style_tag).all()
        assert latest["strategy_id"].eq(strategy_id).all()


def test_build_multi_strategy_signal_frames_returns_empty_schema_when_no_signals() -> None:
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
            }
        ]
    )
    histories = {
        "110001": pd.DataFrame(
            {
                "date": ["2026-01-01"],
                "close": [100.0],
                "volume": [1_000_000],
            }
        )
    }
    stock_histories = {
        "000001": pd.DataFrame(
            {
                "date": ["2026-01-01"],
                "close": [10.0],
                "volume": [10_000_000],
            }
        )
    }
    strategies = build_default_strategy_library()

    outputs = build_multi_strategy_signal_frames(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        strategies=strategies,
        warmup_days=1,
    )

    for strategy_id, strategy in strategies.items():
        signals = outputs[strategy_id]["signals"]
        latest = outputs[strategy_id]["latest_selection"]

        assert signals.empty
        assert latest.empty
        assert {"strategy_id", "strategy_name", "style_tag", "target_weight", "date"}.issubset(signals.columns)
        assert {"strategy_id", "strategy_name", "style_tag"}.issubset(latest.columns)
        assert signals["strategy_id"].dtype == object
        assert latest["strategy_name"].dtype == object


def test_build_multi_strategy_signal_frames_rejects_mismatched_strategy_ids() -> None:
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
            }
        ]
    )
    histories = {
        "110001": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03"],
                "close": [100.0, 101.0, 102.0],
                "volume": [1_000_000, 1_100_000, 1_200_000],
            }
        )
    }
    stock_histories = {
        "000001": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03"],
                "close": [10.0, 10.1, 10.2],
                "volume": [10_000_000, 10_100_000, 10_200_000],
            }
        )
    }
    strategy = StrategyDefinition(
        strategy_id="actual_strategy_id",
        name="Mismatch",
        style_tag="balanced",
        portfolio_size=1,
        min_amount=1_000_000,
        min_listing_age_days=60,
        factor_weights={"double_low": 1.0},
    )

    with pytest.raises(ValueError, match="Strategy mapping key 'expected_strategy_id' does not match strategy_id 'actual_strategy_id'"):
        build_multi_strategy_signal_frames(
            snapshot=snapshot,
            histories=histories,
            stock_histories=stock_histories,
            strategies={"expected_strategy_id": strategy},
            warmup_days=1,
        )


def test_build_rolling_signal_frame_matches_explicit_legacy_strategy_output() -> None:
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
    legacy_strategy = StrategyDefinition(
        strategy_id="legacy_rolling",
        name="Legacy Rolling",
        style_tag="balanced",
        portfolio_size=1,
        min_amount=1_000_000,
        min_listing_age_days=60,
        exclude_redeem=True,
        factor_weights=dict(DEFAULT_FACTOR_WEIGHTS),
    )

    signals, latest = build_rolling_signal_frame(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        min_amount=legacy_strategy.min_amount,
        top_n=legacy_strategy.portfolio_size,
        warmup_days=1,
    )
    outputs = build_multi_strategy_signal_frames(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        strategies={legacy_strategy.strategy_id: legacy_strategy},
        warmup_days=1,
    )

    baseline_signals = outputs[legacy_strategy.strategy_id]["signals"]
    baseline_latest = outputs[legacy_strategy.strategy_id]["latest_selection"]

    pd.testing.assert_frame_equal(signals, baseline_signals.drop(columns=["strategy_id", "strategy_name", "style_tag"]))
    pd.testing.assert_frame_equal(latest, baseline_latest.drop(columns=["strategy_id", "strategy_name", "style_tag"]))


def test_build_rolling_signal_frame_does_not_depend_on_strategy_library() -> None:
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

    def _unexpected_library_lookup() -> dict[str, StrategyDefinition]:
        raise AssertionError("build_rolling_signal_frame should not consult the strategy library")

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(
        pipeline_module,
        "build_default_strategy_library",
        _unexpected_library_lookup,
        raising=False,
    )
    try:
        signals, latest = build_rolling_signal_frame(
            snapshot=snapshot,
            histories=histories,
            stock_histories=stock_histories,
            min_amount=1_000_000,
            top_n=1,
            warmup_days=1,
        )
    finally:
        monkeypatch.undo()

    assert signals["date"].nunique() == 2
    assert latest["symbol"].tolist() == ["110001"]


def test_build_rolling_signal_frame_normalizes_string_close_for_next_return() -> None:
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
            }
        ]
    )
    histories = {
        "110001": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03"],
                "close": ["100.0", "110.0", "121.0"],
                "volume": [1_000_000, 1_100_000, 1_200_000],
            }
        )
    }
    stock_histories = {
        "000001": pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-02", "2026-01-03"],
                "close": ["10.0", "10.5", "11.0"],
                "volume": [10_000_000, 10_100_000, 10_200_000],
            }
        )
    }

    signals, latest = build_rolling_signal_frame(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        min_amount=1_000_000,
        top_n=1,
        warmup_days=1,
    )

    assert signals["next_return"].tolist() == pytest.approx([0.1])
    assert latest["next_return"].tolist() == pytest.approx([0.1])


def test_build_rolling_signal_frame_returns_plain_empty_frames_when_no_signals() -> None:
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
            }
        ]
    )
    histories = {
        "110001": pd.DataFrame(
            {
                "date": ["2026-01-01"],
                "close": [100.0],
                "volume": [1_000_000],
            }
        )
    }
    stock_histories = {
        "000001": pd.DataFrame(
            {
                "date": ["2026-01-01"],
                "close": [10.0],
                "volume": [10_000_000],
            }
        )
    }

    signals, latest = build_rolling_signal_frame(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        min_amount=1_000_000,
        top_n=1,
        warmup_days=1,
    )

    assert signals.empty
    assert latest.empty
    assert list(signals.columns) == []
    assert list(latest.columns) == []


def test_build_rolling_signal_frame_emits_no_future_warning() -> None:
    snapshot = pd.DataFrame(
        [
            {
                "symbol": "123126",
                "bond_name": "瑞丰转债",
                "stock_symbol": "300243",
                "convert_premium_rate": 10.0,
                "transfer_value": 100.0,
                "amount": 30_000_000,
                "remaining_size": 8.0,
                "listing_date": "2021-01-01",
                "redeem_status": "正常",
            }
        ]
    )
    dates = pd.date_range("2024-01-01", periods=80, freq="B").strftime("%Y-%m-%d")
    histories = {
        "123126": pd.DataFrame(
            {
                "date": dates,
                "close": [100.0 + index * 0.1 for index in range(80)],
                "volume": [1_000_000 + index for index in range(80)],
            }
        )
    }
    stock_histories = {
        "300243": pd.DataFrame(
            {
                "date": dates,
                "close": [10.0 + index * 0.01 for index in range(80)],
                "volume": [8_000_000 + index for index in range(80)],
            }
        )
    }

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        build_rolling_signal_frame(
            snapshot=snapshot,
            histories=histories,
            stock_histories=stock_histories,
            min_amount=1_000_000,
            top_n=1,
            warmup_days=20,
        )

    assert not [warning for warning in caught if issubclass(warning.category, FutureWarning)]
