from pathlib import Path
from types import SimpleNamespace

import pandas as pd

import cb_qmt_ai.workflow.run_daily as run_daily_module
from cb_qmt_ai.backtest.engine import BacktestResult
from cb_qmt_ai.strategy.library import build_default_strategy_library
from cb_qmt_ai.workflow.run_daily import run_daily_workflow


def _install_stubbed_workflow(monkeypatch, *, latest_date: str = "2026-05-14") -> dict[str, dict[str, pd.DataFrame]]:
    snapshot = pd.DataFrame(
        [
            {
                "symbol": "110001",
                "bond_name": "A",
                "stock_symbol": "000001",
                "amount": 5_000_000,
                "redeem_status": "正常",
                "cb_close": 101.0,
            },
            {
                "symbol": "110002",
                "bond_name": "B",
                "stock_symbol": "000002",
                "amount": 4_000_000,
                "redeem_status": "正常",
                "cb_close": 102.0,
            },
        ]
    )
    candidates = snapshot.copy()
    strategies = build_default_strategy_library()

    def make_selection(strategy_id: str, symbol: str, weight: float, score: float) -> pd.DataFrame:
        strategy = strategies[strategy_id]
        return pd.DataFrame(
            [
                {
                    "date": latest_date,
                    "symbol": symbol,
                    "bond_name": f"{strategy_id}-{symbol}",
                    "price": 100.0 if symbol == "110001" else 120.0,
                    "cb_close": 100.0 if symbol == "110001" else 120.0,
                    "next_return": 0.01,
                    "target_weight": weight,
                    "score": score,
                    "strategy_id": strategy.strategy_id,
                    "strategy_name": strategy.name,
                    "style_tag": strategy.style_tag,
                }
            ]
        )

    strategy_outputs = {
        "baseline_multi_factor": {
            "signals": make_selection("baseline_multi_factor", "110001", 1.0, 0.10),
            "latest_selection": make_selection("baseline_multi_factor", "110001", 1.0, 0.10),
        },
        "pure_double_low": {
            "signals": make_selection("pure_double_low", "110002", 1.0, 0.20),
            "latest_selection": make_selection("pure_double_low", "110002", 1.0, 0.20),
        },
        "double_low_momentum": {
            "signals": make_selection("double_low_momentum", "110001", 1.0, 0.30),
            "latest_selection": make_selection("double_low_momentum", "110001", 1.0, 0.30),
        },
    }

    metric_by_strategy = {
        "baseline_multi_factor": {
            "total_return": 0.11,
            "annualized_return": 0.08,
            "max_drawdown": -0.07,
            "annualized_volatility": 0.10,
            "sharpe_ratio": 0.80,
            "recent_3m_return": 0.03,
            "recent_6m_return": 0.05,
        },
        "pure_double_low": {
            "total_return": 0.09,
            "annualized_return": 0.06,
            "max_drawdown": -0.05,
            "annualized_volatility": 0.08,
            "sharpe_ratio": 0.75,
            "recent_3m_return": 0.02,
            "recent_6m_return": 0.04,
        },
        "double_low_momentum": {
            "total_return": 0.13,
            "annualized_return": 0.09,
            "max_drawdown": -0.06,
            "annualized_volatility": 0.09,
            "sharpe_ratio": 0.90,
            "recent_3m_return": 0.04,
            "recent_6m_return": 0.06,
        },
    }
    recommended = pd.DataFrame(
        [
            {
                "strategy_id": "double_low_momentum",
                "strategy_name": strategies["double_low_momentum"].name,
                "recommendation_score": 0.92,
            },
            {
                "strategy_id": "baseline_multi_factor",
                "strategy_name": strategies["baseline_multi_factor"].name,
                "recommendation_score": 0.71,
            },
            {
                "strategy_id": "pure_double_low",
                "strategy_name": strategies["pure_double_low"].name,
                "recommendation_score": 0.68,
            },
        ]
    )

    class StubClient:
        diagnostics = {"fetch_snapshot": "stubbed"}

        def fetch_histories(self, symbols: list[str], history_days: int) -> dict[str, pd.DataFrame]:
            return {}

        def fetch_stock_histories(self, symbols: list[str], history_days: int) -> dict[str, pd.DataFrame]:
            return {}

    def fake_build_candidate_bundle(client, min_amount: float, top_n: int):
        return SimpleNamespace(
            snapshot=snapshot,
            candidates=candidates,
            selected=pd.DataFrame(),
            source="stubbed",
        )

    def fake_run_backtest(signals: pd.DataFrame, initial_cash: float) -> BacktestResult:
        strategy_id = signals["strategy_id"].iloc[0]
        total_return = metric_by_strategy[strategy_id]["total_return"]
        equity_curve = pd.DataFrame(
            [
                {"date": "2026-05-13", "equity": initial_cash, "portfolio_return": 0.0},
                {"date": latest_date, "equity": initial_cash * (1 + total_return), "portfolio_return": total_return},
            ]
        )
        return BacktestResult(equity_curve=equity_curve, trades=signals.to_dict("records"))

    def fake_summarize_equity_curve(equity_curve: pd.DataFrame) -> dict[str, float]:
        total_return = round(equity_curve["portfolio_return"].iloc[-1], 2)
        for strategy_id, metrics in metric_by_strategy.items():
            if metrics["total_return"] == total_return:
                return dict(metrics)
        raise AssertionError(f"Unexpected total return {total_return}")

    monkeypatch.setattr(run_daily_module, "AKShareClient", StubClient)
    monkeypatch.setattr(run_daily_module, "build_candidate_bundle", fake_build_candidate_bundle)
    monkeypatch.setattr(run_daily_module, "build_default_strategy_library", lambda: strategies)
    monkeypatch.setattr(
        run_daily_module,
        "build_multi_strategy_signal_frames",
        lambda snapshot, histories, stock_histories, strategies, warmup_days: strategy_outputs,
    )
    monkeypatch.setattr(run_daily_module, "run_backtest", fake_run_backtest)
    monkeypatch.setattr(run_daily_module, "summarize_equity_curve", fake_summarize_equity_curve)
    monkeypatch.setattr(run_daily_module, "build_strategy_recommendations", lambda metrics: recommended)
    return strategy_outputs


def test_run_daily_workflow_writes_strategy_reports(tmp_path: Path, monkeypatch) -> None:
    strategy_outputs = _install_stubbed_workflow(monkeypatch)

    summary = run_daily_workflow(base_dir=tmp_path)

    assert summary["status"] == "ok"
    assert "strategy_metrics_path" in summary
    assert "strategy_recommendations_path" in summary
    assert "strategy_holdings_path" in summary
    assert summary["recommended_strategy_ids"] == [
        "double_low_momentum",
        "baseline_multi_factor",
        "pure_double_low",
    ]
    assert summary["selected_count"] == 1

    strategy_metrics = pd.read_csv(summary["strategy_metrics_path"])
    assert strategy_metrics["strategy_id"].tolist() == list(strategy_outputs)
    assert set(["strategy_name", "style_tag", "total_return", "recent_3m_return", "recent_6m_return"]).issubset(
        strategy_metrics.columns
    )

    recommendations = pd.read_csv(summary["strategy_recommendations_path"])
    assert recommendations["strategy_id"].tolist() == summary["recommended_strategy_ids"]

    recommended_holdings = pd.read_csv(summary["strategy_holdings_path"])
    assert recommended_holdings["strategy_id"].tolist() == summary["recommended_strategy_ids"]

    latest_signals = pd.read_csv(summary["signals_path"])
    selected = pd.read_csv(summary["selected_path"])
    orders = pd.read_csv(summary["orders_path"])
    equity_curve = pd.read_csv(summary["report_path"])

    assert latest_signals["strategy_id"].eq("double_low_momentum").all()
    assert selected["strategy_id"].eq("double_low_momentum").all()
    assert selected["symbol"].astype(str).tolist() == ["110001"]
    assert orders["symbol"].astype(str).tolist() == ["110001"]
    assert equity_curve["equity"].iloc[-1] == 113000.0


def test_run_daily_workflow_returns_summary(tmp_path: Path, monkeypatch) -> None:
    _install_stubbed_workflow(monkeypatch)
    summary = run_daily_workflow(base_dir=tmp_path)

    assert summary["status"] == "ok"
    assert "signals_path" in summary
    assert "diagnostics" in summary


def test_run_daily_workflow_writes_report_page(tmp_path: Path, monkeypatch) -> None:
    _install_stubbed_workflow(monkeypatch)

    summary = run_daily_workflow(base_dir=tmp_path)

    assert "report_page_path" in summary
    report_html = Path(summary["report_page_path"]).read_text(encoding="utf-8")
    assert "Strategy Ranking" in report_html
    assert "Recommended Holdings" in report_html


def test_run_daily_workflow_reads_histories_from_sqlite_after_sync(tmp_path: Path, monkeypatch) -> None:
    _install_stubbed_workflow(monkeypatch)

    summary = run_daily_workflow(base_dir=tmp_path)

    assert Path(summary["report_page_path"]).exists()
    assert Path(tmp_path / "data/sqlite/cb_qmt_ai.db").exists()


def test_run_daily_workflow_persists_strategy_and_execution_records(tmp_path: Path, monkeypatch) -> None:
    _install_stubbed_workflow(monkeypatch)

    summary = run_daily_workflow(base_dir=tmp_path)

    import sqlite3

    conn = sqlite3.connect(tmp_path / "data/sqlite/cb_qmt_ai.db")
    try:
        strategy_run_count = conn.execute("select count(*) from strategy_run").fetchone()[0]
        strategy_holding_count = conn.execute("select count(*) from strategy_holding").fetchone()[0]
        strategy_recommendation_count = conn.execute("select count(*) from strategy_recommendation").fetchone()[0]
        execution_action_count = conn.execute("select count(*) from execution_action").fetchone()[0]
        sim_account_count = conn.execute("select count(*) from sim_account").fetchone()[0]
        sim_position_count = conn.execute("select count(*) from sim_position").fetchone()[0]
        sim_trade_count = conn.execute("select count(*) from sim_trade").fetchone()[0]
        strategy_health_count = conn.execute("select count(*) from strategy_health").fetchone()[0]
    finally:
        conn.close()

    assert summary["status"] == "ok"
    assert strategy_run_count == 3
    assert strategy_holding_count == 3
    assert strategy_recommendation_count == 3
    assert execution_action_count == 1
    assert sim_account_count == 1
    assert sim_position_count == 1
    assert sim_trade_count == 1
    assert strategy_health_count == 3


def test_run_daily_workflow_is_idempotent_for_same_day_rerun(tmp_path: Path, monkeypatch) -> None:
    _install_stubbed_workflow(monkeypatch)

    first = run_daily_workflow(base_dir=tmp_path)
    second = run_daily_workflow(base_dir=tmp_path)

    import sqlite3

    conn = sqlite3.connect(tmp_path / "data/sqlite/cb_qmt_ai.db")
    try:
        sim_trade_count = conn.execute("select count(*) from sim_trade").fetchone()[0]
        execution_action_count = conn.execute("select count(*) from execution_action").fetchone()[0]
        sim_position_count = conn.execute("select count(*) from sim_position").fetchone()[0]
        strategy_health_count = conn.execute("select count(*) from strategy_health").fetchone()[0]
    finally:
        conn.close()

    assert first["status"] == "ok"
    assert second["status"] == "ok"
    assert sim_trade_count == 1
    assert execution_action_count == 1
    assert sim_position_count == 1
    assert strategy_health_count == 3
