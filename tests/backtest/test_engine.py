import pandas as pd

from cb_qmt_ai.backtest.engine import run_backtest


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
