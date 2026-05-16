import json
from pathlib import Path
from urllib.request import urlopen
import socketserver
import threading

from tests.data.test_sqlite_store import seed_browser_db

from cb_qmt_ai.web.app import create_handler_class
from cb_qmt_ai.web.page import build_page_html


def test_build_page_html_contains_main_sections() -> None:
    html = build_page_html()
    assert "数据库浏览页" in html
    assert "运行日期" in html
    assert "策略结果" in html
    assert "模拟账户摘要" in html
    assert "策略健康度" in html
    assert "执行动作" in html
    assert "/api/dates" in html


def test_dates_endpoint_returns_json(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)
    payload = _request_json(db_path, "/api/dates")

    assert payload["latest"] == "2026-05-15"
    assert payload["dates"] == ["2026-05-15", "2026-05-14"]


def test_overview_endpoint_returns_summary_and_db_stats(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)
    payload = _request_json(db_path, "/api/overview?date=2026-05-15")

    assert payload["top_strategy_id"] == "baseline_multi_factor"
    assert "db_stats" in payload
    assert payload["db_stats"]["bond_daily_rows"] == 1


def test_account_endpoint_returns_sim_account_summary(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)
    payload = _request_json(db_path, "/api/account?date=2026-05-15")

    assert payload["account_id"] == "default_sim"
    assert payload["total_asset"] == 99999.716


def test_health_endpoint_returns_strategy_health_rows(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_browser_db(db_path)
    payload = _request_json(db_path, "/api/health?date=2026-05-15")

    assert len(payload["rows"]) == 1
    assert payload["rows"][0]["health_status"] == "观察"


def _request_json(db_path: Path, path: str) -> dict:
    handler_class = create_handler_class(db_path)
    with socketserver.TCPServer(("127.0.0.1", 0), handler_class) as server:
        port = server.server_address[1]
        thread = threading.Thread(target=server.handle_request, daemon=True)
        thread.start()
        with urlopen(f"http://127.0.0.1:{port}{path}") as response:
            return json.loads(response.read().decode("utf-8"))
