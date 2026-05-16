from pathlib import Path
import sqlite3

import pandas as pd

from cb_qmt_ai.config import Settings
from cb_qmt_ai.data.sqlite_store import SQLiteStore


def seed_browser_db(db_path: Path) -> SQLiteStore:
    store = SQLiteStore(db_path)
    store.initialize_schema()
    timestamp = "2026-05-15T10:00:00"

    store.upsert_bond_snapshot(
        pd.DataFrame(
            [
                {
                    "snapshot_date": "2026-05-15",
                    "bond_symbol": "118018",
                    "bond_name": "瑞科转债",
                    "stock_symbol": "688323",
                    "cb_close": 163.178,
                    "source": "live",
                    "updated_at": timestamp,
                }
            ]
        )
    )
    store.upsert_bond_daily(
        pd.DataFrame(
            [
                {
                    "bond_symbol": "118018",
                    "trade_date": "2026-05-14",
                    "close": 160.0,
                    "source": "live",
                    "updated_at": timestamp,
                }
            ]
        )
    )
    store.upsert_stock_daily(
        pd.DataFrame(
            [
                {
                    "stock_symbol": "688323",
                    "trade_date": "2026-05-14",
                    "close": 25.0,
                    "source": "live",
                    "updated_at": timestamp,
                }
            ]
        )
    )
    store.upsert_strategy_run(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "baseline_multi_factor",
                    "strategy_name": "Baseline Multi-Factor",
                    "style_tag": "balanced",
                    "recommendation_score": 0.85,
                    "annualized_return": 0.15,
                    "max_drawdown": -0.24,
                    "annualized_volatility": 0.15,
                    "sharpe_ratio": 0.97,
                    "recent_3m_return": 0.23,
                    "recent_6m_return": 0.38,
                    "selected_count": 5,
                    "updated_at": timestamp,
                },
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "pure_double_low",
                    "strategy_name": "Pure Double Low",
                    "style_tag": "defensive",
                    "recommendation_score": 0.75,
                    "annualized_return": 0.16,
                    "max_drawdown": -0.27,
                    "annualized_volatility": 0.16,
                    "sharpe_ratio": 1.02,
                    "recent_3m_return": 0.22,
                    "recent_6m_return": 0.39,
                    "selected_count": 5,
                    "updated_at": timestamp,
                },
                {
                    "run_date": "2026-05-14",
                    "strategy_id": "pure_double_low",
                    "strategy_name": "Pure Double Low",
                    "style_tag": "defensive",
                    "recommendation_score": 0.70,
                    "annualized_return": 0.15,
                    "max_drawdown": -0.28,
                    "annualized_volatility": 0.16,
                    "sharpe_ratio": 0.98,
                    "recent_3m_return": 0.21,
                    "recent_6m_return": 0.37,
                    "selected_count": 5,
                    "updated_at": "2026-05-14T10:00:00",
                },
            ]
        )
    )
    store.upsert_strategy_holding(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "baseline_multi_factor",
                    "bond_symbol": "118018",
                    "bond_name": "瑞科转债",
                    "target_weight": 0.2,
                    "price": 163.178,
                    "score": 0.34,
                    "updated_at": timestamp,
                },
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "pure_double_low",
                    "bond_symbol": "111010",
                    "bond_name": "立昂转债",
                    "target_weight": 0.2,
                    "price": 153.383,
                    "score": 0.13,
                    "updated_at": timestamp,
                },
            ]
        )
    )
    store.upsert_strategy_recommendation(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "rank_no": 1,
                    "strategy_id": "baseline_multi_factor",
                    "strategy_name": "Baseline Multi-Factor",
                    "recommendation_score": 0.85,
                    "updated_at": timestamp,
                },
                {
                    "run_date": "2026-05-15",
                    "rank_no": 2,
                    "strategy_id": "pure_double_low",
                    "strategy_name": "Pure Double Low",
                    "recommendation_score": 0.75,
                    "updated_at": timestamp,
                },
            ]
        )
    )
    store.insert_execution_actions(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "baseline_multi_factor",
                    "bond_symbol": "118018",
                    "action_type": "rebalance",
                    "side": "BUY",
                    "price": 163.178,
                    "quantity": 122,
                    "status": "submitted",
                    "broker_order_id": "SIM-1",
                    "message": "simulated order",
                    "created_at": timestamp,
                }
            ]
        )
    )
    store.upsert_sim_account(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "account_id": "default_sim",
                    "cash": 80100.0,
                    "market_value": 19899.716,
                    "total_asset": 99999.716,
                    "nav": 0.99999716,
                    "daily_pnl": -0.284,
                    "daily_return": -0.00000284,
                    "updated_at": timestamp,
                }
            ]
        )
    )
    store.upsert_sim_positions(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "account_id": "default_sim",
                    "bond_symbol": "118018",
                    "bond_name": "瑞科转债",
                    "quantity": 122,
                    "avg_cost": 163.0,
                    "close_price": 163.178,
                    "market_value": 19907.716,
                    "unrealized_pnl": 21.716,
                    "updated_at": timestamp,
                }
            ]
        )
    )
    store.insert_sim_trades(
        pd.DataFrame(
            [
                {
                    "trade_id": "SIMTRADE-1",
                    "run_date": "2026-05-15",
                    "account_id": "default_sim",
                    "strategy_id": "baseline_multi_factor",
                    "bond_symbol": "118018",
                    "side": "BUY",
                    "price": 163.178,
                    "quantity": 122,
                    "amount": 19907.716,
                    "status": "filled",
                    "message": "filled",
                    "created_at": timestamp,
                }
            ]
        )
    )
    store.upsert_strategy_health(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "baseline_multi_factor",
                    "strategy_name": "Baseline Multi-Factor",
                    "recent_20d_backtest_return": 0.23,
                    "recent_20d_sim_return": 0.18,
                    "return_gap": -0.05,
                    "recent_20d_execution_fill_rate": 1.0,
                    "recent_20d_max_drawdown": -0.04,
                    "health_status": "观察",
                    "updated_at": timestamp,
                }
            ]
        )
    )
    return store


def test_sqlite_store_initializes_all_tables(tmp_path: Path) -> None:
    settings = Settings(base_dir=tmp_path)
    store = SQLiteStore(settings.sqlite_db_path)

    store.initialize_schema()

    conn = sqlite3.connect(settings.sqlite_db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    finally:
        conn.close()

    assert {
        "bond_daily",
        "stock_daily",
        "bond_snapshot",
        "workflow_run",
        "strategy_run",
        "strategy_holding",
        "strategy_recommendation",
        "execution_action",
        "sim_account",
        "sim_position",
        "sim_trade",
        "strategy_health",
    }.issubset(tables)


def test_upsert_bond_snapshot_replaces_same_day_rows(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()
    first = pd.DataFrame(
        [
            {
                "snapshot_date": "2026-05-15",
                "bond_symbol": "118018",
                "bond_name": "A",
                "source": "live",
                "updated_at": "2026-05-15T10:00:00",
            }
        ]
    )
    second = pd.DataFrame(
        [
            {
                "snapshot_date": "2026-05-15",
                "bond_symbol": "118018",
                "bond_name": "B",
                "source": "live",
                "updated_at": "2026-05-15T10:05:00",
            }
        ]
    )

    store.upsert_bond_snapshot(first)
    store.upsert_bond_snapshot(second)

    rows = store.read_bond_snapshot("2026-05-15")
    assert rows.loc[0, "bond_name"] == "B"


def test_upsert_bond_snapshot_serializes_timestamp_values(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()

    store.upsert_bond_snapshot(
        pd.DataFrame(
            [
                {
                    "snapshot_date": "2026-05-15",
                    "bond_symbol": "118018",
                    "bond_name": "瑞科转债",
                    "listing_date": pd.Timestamp("2022-09-08"),
                    "source": "live",
                    "updated_at": "2026-05-15T10:00:00",
                }
            ]
        )
    )

    rows = store.read_bond_snapshot("2026-05-15")
    assert rows.loc[0, "listing_date"] == "2022-09-08"


def test_get_latest_bond_trade_date_returns_max_date(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()
    frame = pd.DataFrame(
        [
            {
                "bond_symbol": "118018",
                "trade_date": "2026-05-14",
                "close": 100.0,
                "source": "live",
                "updated_at": "2026-05-15T10:00:00",
            },
            {
                "bond_symbol": "118018",
                "trade_date": "2026-05-15",
                "close": 101.0,
                "source": "live",
                "updated_at": "2026-05-15T10:00:00",
            },
        ]
    )

    store.upsert_bond_daily(frame)

    assert store.get_latest_bond_trade_date("118018") == "2026-05-15"


def test_upsert_strategy_results_and_recommendations(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()

    store.upsert_strategy_run(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "pure_double_low",
                    "strategy_name": "Pure Double Low",
                    "style_tag": "defensive",
                    "recommendation_score": 0.81,
                    "annualized_return": 0.17,
                    "max_drawdown": -0.27,
                    "annualized_volatility": 0.16,
                    "sharpe_ratio": 1.09,
                    "recent_3m_return": 0.26,
                    "recent_6m_return": 0.44,
                    "selected_count": 5,
                    "updated_at": "2026-05-15T10:00:00",
                }
            ]
        )
    )
    store.upsert_strategy_holding(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "pure_double_low",
                    "bond_symbol": "118018",
                    "bond_name": "瑞科转债",
                    "target_weight": 0.2,
                    "price": 163.178,
                    "score": 0.22,
                    "updated_at": "2026-05-15T10:00:00",
                }
            ]
        )
    )
    store.upsert_strategy_recommendation(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "rank_no": 1,
                    "strategy_id": "pure_double_low",
                    "strategy_name": "Pure Double Low",
                    "recommendation_score": 0.81,
                    "updated_at": "2026-05-15T10:00:00",
                }
            ]
        )
    )

    assert len(store.read_strategy_run("2026-05-15")) == 1
    assert len(store.read_strategy_holding("2026-05-15", "pure_double_low")) == 1
    assert len(store.read_strategy_recommendations("2026-05-15")) == 1


def test_upsert_execution_actions(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()

    store.insert_execution_actions(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-15",
                    "strategy_id": "pure_double_low",
                    "bond_symbol": "118018",
                    "action_type": "rebalance",
                    "side": "BUY",
                    "price": 163.178,
                    "quantity": 122,
                    "status": "submitted",
                    "broker_order_id": "SIM-1",
                    "message": "ok",
                    "created_at": "2026-05-15T10:00:00",
                }
            ]
        )
    )

    rows = store.read_execution_actions("2026-05-15")
    assert rows.loc[0, "status"] == "submitted"


def test_upsert_sim_account_and_positions(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()

    store.upsert_sim_account(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-16",
                    "account_id": "default_sim",
                    "cash": 50000.0,
                    "market_value": 52000.0,
                    "total_asset": 102000.0,
                    "nav": 1.02,
                    "daily_pnl": 2000.0,
                    "daily_return": 0.02,
                    "updated_at": "2026-05-16T10:00:00",
                }
            ]
        )
    )
    store.upsert_sim_positions(
        pd.DataFrame(
            [
                {
                    "run_date": "2026-05-16",
                    "account_id": "default_sim",
                    "bond_symbol": "118018",
                    "bond_name": "瑞科转债",
                    "quantity": 100,
                    "avg_cost": 160.0,
                    "close_price": 163.178,
                    "market_value": 16317.8,
                    "unrealized_pnl": 317.8,
                    "updated_at": "2026-05-16T10:00:00",
                }
            ]
        )
    )

    assert len(store.read_sim_account("2026-05-16")) == 1
    assert len(store.read_sim_positions("2026-05-16", "default_sim")) == 1
