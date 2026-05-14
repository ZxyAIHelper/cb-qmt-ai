from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class BacktestResult:
    equity_curve: pd.DataFrame
    trades: list[dict]


def run_backtest(signals: pd.DataFrame, initial_cash: float) -> BacktestResult:
    weighted = signals.copy()
    weighted["weighted_return"] = weighted["target_weight"] * weighted["next_return"]
    daily_returns = (
        weighted.groupby("date", as_index=False)["weighted_return"]
        .sum()
        .rename(columns={"weighted_return": "portfolio_return"})
    )
    equity = initial_cash
    rows = []
    for row in daily_returns.itertuples(index=False):
        equity *= 1 + row.portfolio_return
        rows.append({"date": row.date, "equity": equity, "portfolio_return": row.portfolio_return})
    equity_curve = pd.DataFrame(rows)
    return BacktestResult(equity_curve=equity_curve, trades=signals.to_dict("records"))
