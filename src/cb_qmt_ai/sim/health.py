from __future__ import annotations

from datetime import datetime

import pandas as pd


def build_strategy_health_frame(
    run_date: str,
    strategy_metrics: pd.DataFrame,
    sim_account_history: pd.DataFrame,
    sim_trade_history: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict] = []
    timestamp = datetime.now().isoformat(timespec="seconds")
    sim_return = _compute_sim_return(sim_account_history)
    sim_max_drawdown = _compute_sim_max_drawdown(sim_account_history)

    for row in strategy_metrics.to_dict("records"):
        strategy_id = str(row["strategy_id"])
        backtest_return = float(row.get("recent_3m_return", 0.0) or 0.0)
        strategy_trades = sim_trade_history[
            sim_trade_history["strategy_id"].astype(str) == strategy_id
        ] if not sim_trade_history.empty and "strategy_id" in sim_trade_history.columns else pd.DataFrame()
        fill_rate = _compute_fill_rate(strategy_trades)
        return_gap = (sim_return - backtest_return) if sim_return is not None else None
        health_status = _classify_health(return_gap, fill_rate, sim_max_drawdown)
        rows.append(
            {
                "run_date": run_date,
                "strategy_id": strategy_id,
                "strategy_name": str(row.get("strategy_name", strategy_id)),
                "recent_20d_backtest_return": backtest_return,
                "recent_20d_sim_return": sim_return,
                "return_gap": return_gap,
                "recent_20d_execution_fill_rate": fill_rate,
                "recent_20d_max_drawdown": sim_max_drawdown,
                "health_status": health_status,
                "updated_at": timestamp,
            }
        )
    return pd.DataFrame(rows)


def _compute_sim_return(sim_account_history: pd.DataFrame) -> float | None:
    if sim_account_history.empty or "nav" not in sim_account_history.columns:
        return None
    history = sim_account_history.sort_values("run_date").tail(20)
    if len(history) < 2:
        return None
    start_nav = float(history.iloc[0]["nav"])
    end_nav = float(history.iloc[-1]["nav"])
    if start_nav == 0:
        return None
    return end_nav / start_nav - 1


def _compute_sim_max_drawdown(sim_account_history: pd.DataFrame) -> float:
    if sim_account_history.empty or "nav" not in sim_account_history.columns:
        return 0.0
    history = sim_account_history.sort_values("run_date").tail(20)
    nav = history["nav"].astype(float)
    rolling_peak = nav.cummax()
    drawdown = nav / rolling_peak - 1
    return float(drawdown.min()) if not drawdown.empty else 0.0


def _compute_fill_rate(sim_trade_history: pd.DataFrame) -> float | None:
    if sim_trade_history.empty:
        return None
    filled = int((sim_trade_history["status"] == "filled").sum())
    return filled / len(sim_trade_history)


def _classify_health(
    return_gap: float | None,
    fill_rate: float | None,
    sim_max_drawdown: float | None,
) -> str:
    if (
        (fill_rate is not None and fill_rate < 0.25)
        or (return_gap is not None and return_gap < -0.20)
        or (sim_max_drawdown is not None and sim_max_drawdown < -0.18)
    ):
        return "暂停"
    if (
        (fill_rate is not None and fill_rate < 0.8)
        or (return_gap is not None and return_gap < -0.05)
        or (sim_max_drawdown is not None and sim_max_drawdown < -0.08)
    ):
        return "观察"
    return "正常"
