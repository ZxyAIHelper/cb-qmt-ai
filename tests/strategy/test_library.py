import pandas as pd
import pytest

from cb_qmt_ai.strategy.library import build_default_strategy_library
from cb_qmt_ai.strategy.portfolio import select_portfolio
from cb_qmt_ai.strategy.portfolio import select_portfolio_for_strategy
from cb_qmt_ai.strategy.scoring import score_candidates
from cb_qmt_ai.strategy.types import StrategyDefinition


def test_default_strategy_library_contains_named_strategies() -> None:
    library = build_default_strategy_library()

    assert set(library) == {
        "baseline_multi_factor",
        "pure_double_low",
        "double_low_momentum",
    }

    baseline = library["baseline_multi_factor"]
    assert baseline.strategy_id == "baseline_multi_factor"
    assert baseline.portfolio_size == 5
    assert baseline.factor_weights["double_low"] == 0.28


def test_strategy_definition_factor_weights_are_immutable() -> None:
    strategy = StrategyDefinition(
        strategy_id="test",
        name="Test",
        style_tag="balanced",
        portfolio_size=1,
        min_amount=1_000_000,
        factor_weights={"double_low": 1.0},
    )

    with pytest.raises(TypeError):
        strategy.factor_weights["double_low"] = 0.5


def test_score_candidates_rejects_unknown_factor_names() -> None:
    frame = pd.DataFrame([{"symbol": "110001", "double_low": 120.0}])

    with pytest.raises(ValueError, match="Unknown factor names: not_a_factor"):
        score_candidates(frame, factor_weights={"double_low": 1.0, "not_a_factor": 0.5})


def test_score_candidates_handles_row_level_missing_factor_values() -> None:
    frame = pd.DataFrame(
        [
            {"symbol": "low", "rsi_14": 40.0},
            {"symbol": "missing", "rsi_14": float("nan")},
            {"symbol": "high", "rsi_14": 60.0},
        ]
    )

    result = score_candidates(frame, factor_weights={"rsi_14": 1.0})

    assert result["score"].notna().all()
    assert result["symbol"].tolist() == ["low", "missing", "high"]


def test_score_candidates_uses_amount_as_avg_volume_fallback_when_column_missing() -> None:
    frame = pd.DataFrame(
        [
            {"symbol": "low_amount", "amount": 1_000_000},
            {"symbol": "high_amount", "amount": 5_000_000},
        ]
    )

    expected = score_candidates(
        frame.assign(avg_volume_20d=frame["amount"]),
        factor_weights={"avg_volume_20d": 1.0},
    )
    result = score_candidates(frame, factor_weights={"avg_volume_20d": 1.0})

    assert result["score"].notna().all()
    assert result["score"].tolist() == expected["score"].tolist()
    assert result["symbol"].tolist() == expected["symbol"].tolist()


def test_select_portfolio_for_strategy_attaches_strategy_metadata() -> None:
    library = build_default_strategy_library()
    strategy = library["baseline_multi_factor"]
    frame = pd.DataFrame(
        [
            {
                "symbol": "110001",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "double_low": 120.0,
                "convert_premium_rate": 10.0,
                "price_to_conversion": 1.05,
                "bond_momentum_20d": 0.06,
                "bond_momentum_60d": 0.04,
                "stock_momentum_20d": 0.03,
                "volatility_20d": 0.02,
                "max_drawdown_60d": 0.08,
                "price_percentile_60d": 0.20,
                "rsi_14": 48.0,
                "pure_bond_premium_rate": 0.04,
                "avg_volume_20d": 5_000_000,
                "remaining_size": 10.0,
                "listing_age_days": 200,
            },
            {
                "symbol": "110002",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "double_low": 130.0,
                "convert_premium_rate": 18.0,
                "price_to_conversion": 1.18,
                "bond_momentum_20d": 0.01,
                "bond_momentum_60d": 0.02,
                "stock_momentum_20d": 0.01,
                "volatility_20d": 0.05,
                "max_drawdown_60d": 0.15,
                "price_percentile_60d": 0.55,
                "rsi_14": 58.0,
                "pure_bond_premium_rate": 0.08,
                "avg_volume_20d": 2_000_000,
                "remaining_size": 4.0,
                "listing_age_days": 120,
            },
            {
                "symbol": "110003",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "double_low": 118.0,
                "convert_premium_rate": 8.0,
                "price_to_conversion": 1.02,
                "bond_momentum_20d": 0.08,
                "bond_momentum_60d": 0.05,
                "stock_momentum_20d": 0.06,
                "volatility_20d": 0.015,
                "max_drawdown_60d": 0.05,
                "price_percentile_60d": 0.10,
                "rsi_14": 45.0,
                "pure_bond_premium_rate": 0.03,
                "avg_volume_20d": 6_000_000,
                "remaining_size": 12.0,
                "listing_age_days": 300,
            },
            {
                "symbol": "110004",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "double_low": 125.0,
                "convert_premium_rate": 14.0,
                "price_to_conversion": 1.10,
                "bond_momentum_20d": 0.04,
                "bond_momentum_60d": 0.03,
                "stock_momentum_20d": 0.02,
                "volatility_20d": 0.03,
                "max_drawdown_60d": 0.09,
                "price_percentile_60d": 0.35,
                "rsi_14": 52.0,
                "pure_bond_premium_rate": 0.05,
                "avg_volume_20d": 4_000_000,
                "remaining_size": 9.0,
                "listing_age_days": 180,
            },
            {
                "symbol": "110005",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "double_low": 122.0,
                "convert_premium_rate": 11.0,
                "price_to_conversion": 1.07,
                "bond_momentum_20d": 0.05,
                "bond_momentum_60d": 0.01,
                "stock_momentum_20d": 0.04,
                "volatility_20d": 0.025,
                "max_drawdown_60d": 0.06,
                "price_percentile_60d": 0.25,
                "rsi_14": 49.0,
                "pure_bond_premium_rate": 0.04,
                "avg_volume_20d": 3_500_000,
                "remaining_size": 8.0,
                "listing_age_days": 160,
            },
            {
                "symbol": "110006",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "double_low": 128.0,
                "convert_premium_rate": 16.0,
                "price_to_conversion": 1.15,
                "bond_momentum_20d": 0.02,
                "bond_momentum_60d": 0.02,
                "stock_momentum_20d": 0.01,
                "volatility_20d": 0.045,
                "max_drawdown_60d": 0.11,
                "price_percentile_60d": 0.40,
                "rsi_14": 55.0,
                "pure_bond_premium_rate": 0.06,
                "avg_volume_20d": 2_500_000,
                "remaining_size": 5.0,
                "listing_age_days": 140,
            },
        ]
    )

    selected = select_portfolio_for_strategy(frame, strategy)

    assert len(selected) == strategy.portfolio_size
    assert selected["strategy_id"].nunique() == 1
    assert selected["strategy_id"].iloc[0] == "baseline_multi_factor"
    assert selected["strategy_name"].iloc[0] == "Baseline Multi-Factor"
    assert selected["style_tag"].iloc[0] == "balanced"
    assert "score" in selected.columns


def test_select_portfolio_for_strategy_honors_strategy_filters() -> None:
    strategy = StrategyDefinition(
        strategy_id="filtered",
        name="Filtered",
        style_tag="balanced",
        portfolio_size=1,
        min_amount=1_000_000,
        min_listing_age_days=60,
        exclude_redeem=True,
        factor_weights={"double_low": 1.0},
    )
    frame = pd.DataFrame(
        [
            {
                "symbol": "keep",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "listing_age_days": 120,
                "double_low": 120.0,
            },
            {
                "symbol": "drop_amount",
                "amount": 100_000,
                "redeem_status": "正常",
                "listing_age_days": 120,
                "double_low": 100.0,
            },
            {
                "symbol": "drop_redeem",
                "amount": 5_000_000,
                "redeem_status": "强赎提示",
                "listing_age_days": 120,
                "double_low": 90.0,
            },
        ]
    )

    selected = select_portfolio_for_strategy(frame, strategy)

    assert selected["symbol"].tolist() == ["keep"]


def test_select_portfolio_for_strategy_excludes_under_age_rows() -> None:
    strategy = StrategyDefinition(
        strategy_id="age_filtered",
        name="Age Filtered",
        style_tag="balanced",
        portfolio_size=1,
        min_amount=1_000_000,
        min_listing_age_days=60,
        factor_weights={"double_low": 1.0},
    )
    frame = pd.DataFrame(
        [
            {
                "symbol": "young",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "listing_age_days": 30,
                "double_low": 100.0,
            },
            {
                "symbol": "old",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "listing_age_days": 90,
                "double_low": 110.0,
            },
        ]
    )

    selected = select_portfolio_for_strategy(frame, strategy)

    assert selected["symbol"].tolist() == ["old"]


def test_custom_strategy_weights_change_selection_order() -> None:
    frame = pd.DataFrame(
        [
            {
                "symbol": "A",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "listing_age_days": 120,
                "double_low": 110.0,
                "convert_premium_rate": 10.0,
                "bond_momentum_20d": 0.01,
                "stock_momentum_20d": 0.01,
                "avg_volume_20d": 1_000_000,
            },
            {
                "symbol": "B",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "listing_age_days": 120,
                "double_low": 120.0,
                "convert_premium_rate": 9.0,
                "bond_momentum_20d": 0.08,
                "stock_momentum_20d": 0.07,
                "avg_volume_20d": 4_000_000,
            },
            {
                "symbol": "C",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "listing_age_days": 120,
                "double_low": 130.0,
                "convert_premium_rate": 8.0,
                "bond_momentum_20d": 0.06,
                "stock_momentum_20d": 0.09,
                "avg_volume_20d": 3_000_000,
            },
        ]
    )

    value_strategy = StrategyDefinition(
        strategy_id="value",
        name="Value",
        style_tag="defensive",
        portfolio_size=1,
        min_amount=1_000_000,
        min_listing_age_days=60,
        factor_weights={"double_low": 1.0},
    )
    momentum_strategy = StrategyDefinition(
        strategy_id="momentum",
        name="Momentum",
        style_tag="balanced",
        portfolio_size=1,
        min_amount=1_000_000,
        min_listing_age_days=60,
        factor_weights={"stock_momentum_20d": 1.0},
    )

    value_selected = select_portfolio_for_strategy(frame, value_strategy)
    momentum_selected = select_portfolio_for_strategy(frame, momentum_strategy)

    assert value_selected["symbol"].tolist() == ["A"]
    assert momentum_selected["symbol"].tolist() == ["C"]


def test_legacy_select_portfolio_keeps_expected_ordering() -> None:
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
