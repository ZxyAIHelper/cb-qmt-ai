from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from cb_qmt_ai.config import Settings
from cb_qmt_ai.web.db_queries import (
    load_account_overview,
    list_run_dates,
    load_execution_rows,
    load_holding_rows,
    load_overview,
    load_position_rows,
    load_strategy_health_rows,
    load_strategy_rows,
)
from cb_qmt_ai.web.page import build_page_html


def create_handler_class(db_path: Path):
    class BrowserHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._write_html(build_page_html())
                return
            if parsed.path == "/api/dates":
                dates = list_run_dates(db_path)
                self._write_json({"dates": dates, "latest": dates[0] if dates else None})
                return

            query = parse_qs(parsed.query)
            run_date = query.get("date", [""])[0]
            if parsed.path == "/api/overview":
                self._write_json(load_overview(db_path, run_date))
                return
            if parsed.path == "/api/strategies":
                self._write_json({"rows": load_strategy_rows(db_path, run_date)})
                return
            if parsed.path == "/api/account":
                self._write_json(load_account_overview(db_path, run_date))
                return
            if parsed.path == "/api/holdings":
                strategy_id = query.get("strategy_id", [""])[0]
                self._write_json({"rows": load_holding_rows(db_path, run_date, strategy_id)})
                return
            if parsed.path == "/api/positions":
                self._write_json({"rows": load_position_rows(db_path, run_date)})
                return
            if parsed.path == "/api/executions":
                self._write_json({"rows": load_execution_rows(db_path, run_date)})
                return
            if parsed.path == "/api/health":
                self._write_json({"rows": load_strategy_health_rows(db_path, run_date)})
                return
            self.send_error(404, "Not Found")

        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def _write_json(self, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _write_html(self, body: str) -> None:
            encoded = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    return BrowserHandler


def run_server(db_path: Path, host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), create_handler_class(db_path))
    print(f"Database browser running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main() -> None:
    settings = Settings(base_dir=Path(__file__).resolve().parents[3])
    run_server(settings.sqlite_db_path)


if __name__ == "__main__":
    main()
