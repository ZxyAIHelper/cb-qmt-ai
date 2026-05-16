import pandas as pd

from cb_qmt_ai.sim.health import build_strategy_health_frame


def test_build_strategy_health_frame_marks_strategy_normal_when_gap_small() -> None:
    strategy_metrics = pd.DataFrame(
        [
            {
                "strategy_id": "baseline_multi_factor",
                "strategy_name": "Baseline Multi-Factor",
                "recent_3m_return": 0.10,
                "max_drawdown": -0.05,
            }
        ]
    )
    sim_account_history = pd.DataFrame(
        [
            {"run_date": "2026-05-15", "account_id": "default_sim", "nav": 1.00},
            {"run_date": "2026-05-16", "account_id": "default_sim", "nav": 1.09},
        ]
    )
    sim_trade_history = pd.DataFrame(
        [
            {"run_date": "2026-05-16", "strategy_id": "baseline_multi_factor", "status": "filled"},
            {"run_date": "2026-05-15", "strategy_id": "baseline_multi_factor", "status": "filled"},
        ]
    )

    frame = build_strategy_health_frame(
        run_date="2026-05-16",
        strategy_metrics=strategy_metrics,
        sim_account_history=sim_account_history,
        sim_trade_history=sim_trade_history,
    )

    assert frame.loc[0, "health_status"] == "正常"


def test_build_strategy_health_frame_marks_strategy_observe_when_gap_large() -> None:
    strategy_metrics = pd.DataFrame(
        [
            {
                "strategy_id": "baseline_multi_factor",
                "strategy_name": "Baseline Multi-Factor",
                "recent_3m_return": 0.20,
                "max_drawdown": -0.08,
            }
        ]
    )
    sim_account_history = pd.DataFrame(
        [
            {"run_date": "2026-05-15", "account_id": "default_sim", "nav": 1.00},
            {"run_date": "2026-05-16", "account_id": "default_sim", "nav": 1.02},
        ]
    )
    sim_trade_history = pd.DataFrame(
        [
            {"run_date": "2026-05-16", "strategy_id": "baseline_multi_factor", "status": "rejected"},
            {"run_date": "2026-05-15", "strategy_id": "baseline_multi_factor", "status": "filled"},
        ]
    )

    frame = build_strategy_health_frame(
        run_date="2026-05-16",
        strategy_metrics=strategy_metrics,
        sim_account_history=sim_account_history,
        sim_trade_history=sim_trade_history,
    )

    assert frame.loc[0, "health_status"] == "观察"


def test_build_strategy_health_frame_keeps_strategy_normal_without_enough_sim_history() -> None:
    strategy_metrics = pd.DataFrame(
        [
            {
                "strategy_id": "baseline_multi_factor",
                "strategy_name": "Baseline Multi-Factor",
                "recent_3m_return": 0.20,
            }
        ]
    )
    sim_account_history = pd.DataFrame(
        [
            {"run_date": "2026-05-16", "account_id": "default_sim", "nav": 1.00},
        ]
    )
    sim_trade_history = pd.DataFrame(
        [
            {"run_date": "2026-05-16", "strategy_id": "baseline_multi_factor", "status": "filled"},
        ]
    )

    frame = build_strategy_health_frame(
        run_date="2026-05-16",
        strategy_metrics=strategy_metrics,
        sim_account_history=sim_account_history,
        sim_trade_history=sim_trade_history,
    )

    assert pd.isna(frame.loc[0, "recent_20d_sim_return"])
    assert pd.isna(frame.loc[0, "return_gap"])
    assert frame.loc[0, "health_status"] == "正常"
