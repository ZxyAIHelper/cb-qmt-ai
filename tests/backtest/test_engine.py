import pandas as pd
import pytest

from cb_qmt_ai.backtest.engine import run_backtest
from cb_qmt_ai.backtest.metrics import summarize_equity_curve


def test_run_backtest_returns_equity_curve_and_trades() -> None:
    signals = pd.DataFrame(
        [
            {"date": "2026-01-02", "symbol": "110001", "target_weight": 0.5, "next_return": 0.01},
            {"date": "2026-01-02", "symbol": "110002", "target_weight": 0.5, "next_return": -0.01},
            {"date": "2026-01-03", "symbol": "110001", "target_weight": 1.0, "next_return": 0.02},
        ]
    )

    result = run_backtest(signals, initial_cash=100000)

    assert result.equity_curve["equity"].iloc[-1] == 102000.0
    assert len(result.trades) == 3


def test_summarize_equity_curve_uses_implied_initial_capital_for_metrics() -> None:
    equity_curve = pd.DataFrame(
        [
            {"date": "2026-01-02", "equity": 90000.0, "portfolio_return": -0.10},
            {"date": "2026-01-03", "equity": 99000.0, "portfolio_return": 0.10},
        ]
    )

    summary = summarize_equity_curve(equity_curve)

    assert summary["total_return"] == pytest.approx(-0.01)
    assert summary["annualized_return"] == pytest.approx(-0.7181393044595366)
    assert summary["max_drawdown"] == pytest.approx(-0.10)
    assert summary["annualized_volatility"] == pytest.approx(1.5874507866387546)
    assert summary["sharpe_ratio"] == pytest.approx(-0.45238523959543614)


def test_summarize_equity_curve_handles_first_day_complete_loss() -> None:
    equity_curve = pd.DataFrame(
        [
            {"date": "2026-01-02", "equity": 0.0, "portfolio_return": -1.0},
        ]
    )

    summary = summarize_equity_curve(equity_curve)

    assert summary["total_return"] == pytest.approx(-1.0)
    assert summary["annualized_return"] == pytest.approx(-1.0)
    assert summary["max_drawdown"] == pytest.approx(-1.0)
    assert summary["annualized_volatility"] == pytest.approx(0.0)
    assert summary["sharpe_ratio"] == pytest.approx(0.0)
