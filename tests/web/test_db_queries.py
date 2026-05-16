from pathlib import Path

from tests.data.test_sqlite_store import seed_browser_db

from cb_qmt_ai.web.db_queries import (
    list_run_dates,
    load_account_overview,
    load_execution_rows,
    load_holding_rows,
    load_position_rows,
    load_overview,
    load_strategy_health_rows,
    load_strategy_rows,
)


def test_list_run_dates_returns_descending_dates(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    assert list_run_dates(db_path) == ["2026-05-15", "2026-05-14"]


def test_load_strategy_rows_orders_by_recommendation_score(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    rows = load_strategy_rows(db_path, "2026-05-15")

    assert rows[0]["strategy_id"] == "baseline_multi_factor"
    assert rows[1]["strategy_id"] == "pure_double_low"


def test_load_holding_rows_filters_by_strategy(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    rows = load_holding_rows(db_path, "2026-05-15", "pure_double_low")

    assert len(rows) == 1
    assert rows[0]["bond_symbol"] == "111010"


def test_load_execution_rows_returns_day_actions(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    rows = load_execution_rows(db_path, "2026-05-15")

    assert len(rows) == 1
    assert rows[0]["status"] == "submitted"


def test_load_overview_returns_top_strategy_and_db_stats(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    overview = load_overview(db_path, "2026-05-15")

    assert overview["top_strategy_id"] == "baseline_multi_factor"
    assert overview["execution_count"] == 1
    assert overview["db_stats"]["bond_snapshot_rows"] == 1


def test_load_account_overview_returns_sim_account_snapshot(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    overview = load_account_overview(db_path, "2026-05-15")

    assert overview["account_id"] == "default_sim"
    assert overview["nav"] == 0.99999716


def test_load_position_rows_returns_sim_positions(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    rows = load_position_rows(db_path, "2026-05-15", "default_sim")

    assert len(rows) == 1
    assert rows[0]["bond_symbol"] == "118018"


def test_load_strategy_health_rows_returns_health_status(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)

    rows = load_strategy_health_rows(db_path, "2026-05-15")

    assert len(rows) == 1
    assert rows[0]["health_status"] == "观察"
