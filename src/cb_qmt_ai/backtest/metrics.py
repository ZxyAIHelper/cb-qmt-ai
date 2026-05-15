from __future__ import annotations

import pandas as pd


def _implied_initial_equity(equity_curve: pd.DataFrame) -> float:
    first_equity = float(equity_curve["equity"].iloc[0])
    first_return = float(equity_curve["portfolio_return"].fillna(0.0).iloc[0])
    baseline_divisor = 1.0 + first_return
    if baseline_divisor <= 0.0:
        if first_equity == 0.0 and first_return <= -1.0:
            # The portfolio was wiped out on the first observed day; use a
            # normalized positive baseline so downstream metrics reflect -100%.
            return 1.0
        return first_equity
    return first_equity / baseline_divisor


def total_return(equity_curve: pd.DataFrame) -> float:
    if equity_curve.empty:
        return 0.0
    start = _implied_initial_equity(equity_curve)
    end = float(equity_curve["equity"].iloc[-1])
    return (end - start) / start if start else 0.0


def summarize_equity_curve(equity_curve: pd.DataFrame) -> dict[str, float]:
    if equity_curve.empty:
        return {
            "total_return": 0.0,
            "annualized_return": 0.0,
            "max_drawdown": 0.0,
            "annualized_volatility": 0.0,
            "sharpe_ratio": 0.0,
        }

    returns = equity_curve["portfolio_return"].fillna(0.0)
    total = total_return(equity_curve)
    annualized_return = (1.0 + total) ** (252 / len(equity_curve)) - 1.0
    annualized_volatility = float(returns.std(ddof=0) * (252 ** 0.5))

    baseline_equity = _implied_initial_equity(equity_curve)
    equity_path = pd.concat(
        [pd.Series([baseline_equity], dtype=float), equity_curve["equity"].astype(float)],
        ignore_index=True,
    )
    running_max = equity_path.cummax()
    drawdowns = equity_path.div(running_max).sub(1.0)
    max_drawdown = float(drawdowns.min()) if not drawdowns.empty else 0.0
    sharpe_ratio = annualized_return / annualized_volatility if annualized_volatility else 0.0

    return {
        "total_return": float(total),
        "annualized_return": float(annualized_return),
        "max_drawdown": max_drawdown,
        "annualized_volatility": annualized_volatility,
        "sharpe_ratio": float(sharpe_ratio),
    }
