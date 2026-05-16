from __future__ import annotations

import sqlite3
from pathlib import Path


def list_run_dates(db_path: Path) -> list[str]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT DISTINCT run_date FROM strategy_run ORDER BY run_date DESC"
        ).fetchall()
    return [str(row[0]) for row in rows if row[0] is not None]


def load_overview(db_path: Path, run_date: str) -> dict:
    if not db_path.exists():
        return _empty_overview(run_date)
    with sqlite3.connect(db_path) as conn:
        top_row = conn.execute(
            """
            SELECT sr.strategy_id, sr.strategy_name
            FROM strategy_recommendation sr
            WHERE sr.run_date = ?
            ORDER BY sr.rank_no ASC
            LIMIT 1
            """,
            [run_date],
        ).fetchone()
        recommendation_count = conn.execute(
            "SELECT COUNT(*) FROM strategy_recommendation WHERE run_date = ?",
            [run_date],
        ).fetchone()[0]
        execution_count = conn.execute(
            "SELECT COUNT(*) FROM execution_action WHERE run_date = ?",
            [run_date],
        ).fetchone()[0]
        db_stats = {
            "bond_snapshot_rows": conn.execute("SELECT COUNT(*) FROM bond_snapshot").fetchone()[0],
            "bond_daily_rows": conn.execute("SELECT COUNT(*) FROM bond_daily").fetchone()[0],
            "stock_daily_rows": conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0],
            "strategy_run_rows": conn.execute("SELECT COUNT(*) FROM strategy_run").fetchone()[0],
            "execution_action_rows": conn.execute("SELECT COUNT(*) FROM execution_action").fetchone()[0],
            "latest_bond_trade_date": _scalar(conn, "SELECT MAX(trade_date) FROM bond_daily"),
            "latest_stock_trade_date": _scalar(conn, "SELECT MAX(trade_date) FROM stock_daily"),
            "latest_snapshot_date": _scalar(conn, "SELECT MAX(snapshot_date) FROM bond_snapshot"),
        }
    return {
        "run_date": run_date,
        "top_strategy_id": top_row[0] if top_row else None,
        "top_strategy_name": top_row[1] if top_row else None,
        "recommendation_count": int(recommendation_count),
        "execution_count": int(execution_count),
        "db_stats": db_stats,
    }


def load_account_overview(db_path: Path, run_date: str, account_id: str = "default_sim") -> dict:
    query = """
    SELECT run_date, account_id, cash, market_value, total_asset, nav, daily_pnl, daily_return
    FROM sim_account
    WHERE run_date = ? AND account_id = ?
    LIMIT 1
    """
    rows = _query_dicts(db_path, query, [run_date, account_id])
    if rows:
        return rows[0]
    return {
        "run_date": run_date,
        "account_id": account_id,
        "cash": 0.0,
        "market_value": 0.0,
        "total_asset": 0.0,
        "nav": 0.0,
        "daily_pnl": 0.0,
        "daily_return": 0.0,
    }


def load_strategy_rows(db_path: Path, run_date: str) -> list[dict]:
    query = """
    SELECT
        s.run_date,
        s.strategy_id,
        s.strategy_name,
        s.style_tag,
        COALESCE(r.recommendation_score, s.recommendation_score) AS recommendation_score,
        s.annualized_return,
        s.max_drawdown,
        s.annualized_volatility,
        s.sharpe_ratio,
        s.recent_3m_return,
        s.recent_6m_return,
        s.selected_count
    FROM strategy_run s
    LEFT JOIN strategy_recommendation r
      ON s.run_date = r.run_date AND s.strategy_id = r.strategy_id
    WHERE s.run_date = ?
    ORDER BY COALESCE(r.recommendation_score, s.recommendation_score) DESC, s.strategy_id ASC
    """
    return _query_dicts(db_path, query, [run_date])


def load_holding_rows(db_path: Path, run_date: str, strategy_id: str) -> list[dict]:
    query = """
    SELECT run_date, strategy_id, bond_symbol, bond_name, target_weight, price, score
    FROM strategy_holding
    WHERE run_date = ? AND strategy_id = ?
    ORDER BY bond_symbol ASC
    """
    return _query_dicts(db_path, query, [run_date, strategy_id])


def load_execution_rows(db_path: Path, run_date: str) -> list[dict]:
    query = """
    SELECT run_date, strategy_id, bond_symbol, action_type, side, price, quantity, status, message, created_at
    FROM execution_action
    WHERE run_date = ?
    ORDER BY created_at ASC, bond_symbol ASC
    """
    return _query_dicts(db_path, query, [run_date])


def load_position_rows(db_path: Path, run_date: str, account_id: str = "default_sim") -> list[dict]:
    query = """
    SELECT run_date, account_id, bond_symbol, bond_name, quantity, avg_cost, close_price, market_value, unrealized_pnl
    FROM sim_position
    WHERE run_date = ? AND account_id = ?
    ORDER BY bond_symbol ASC
    """
    return _query_dicts(db_path, query, [run_date, account_id])


def load_strategy_health_rows(db_path: Path, run_date: str) -> list[dict]:
    query = """
    SELECT
        run_date,
        strategy_id,
        strategy_name,
        recent_20d_backtest_return,
        recent_20d_sim_return,
        return_gap,
        recent_20d_execution_fill_rate,
        recent_20d_max_drawdown,
        health_status
    FROM strategy_health
    WHERE run_date = ?
    ORDER BY strategy_id ASC
    """
    return _query_dicts(db_path, query, [run_date])


def _query_dicts(db_path: Path, query: str, params: list[str]) -> list[dict]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def _scalar(conn: sqlite3.Connection, query: str) -> str | None:
    row = conn.execute(query).fetchone()
    if row is None:
        return None
    return row[0]


def _empty_overview(run_date: str) -> dict:
    return {
        "run_date": run_date,
        "top_strategy_id": None,
        "top_strategy_name": None,
        "recommendation_count": 0,
        "execution_count": 0,
        "db_stats": {
            "bond_snapshot_rows": 0,
            "bond_daily_rows": 0,
            "stock_daily_rows": 0,
            "strategy_run_rows": 0,
            "execution_action_rows": 0,
            "latest_bond_trade_date": None,
            "latest_stock_trade_date": None,
            "latest_snapshot_date": None,
        },
    }
