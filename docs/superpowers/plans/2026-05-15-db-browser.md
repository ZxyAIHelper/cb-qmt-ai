# Database Browser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a lightweight local web page that reads business-facing data directly from SQLite, supports switching historical dates, and shows strategy results, holdings, execution actions, and database summary stats.

**Architecture:** Add a minimal web module under `src/cb_qmt_ai/web/` with a small read-only SQLite query layer and a simple HTTP server that serves one HTML page plus a few JSON endpoints. Keep the frontend lightweight with plain HTML/CSS/JS and have it load all displayed content from the SQLite-backed APIs rather than from exported CSV or pre-rendered report snapshots.

**Tech Stack:** Python 3.9, standard-library `http.server` or similarly lightweight built-in server, `sqlite3`, pandas where useful for query shaping, plain HTML/CSS/JS, pytest.

---

## File Structure

- `src/cb_qmt_ai/web/app.py`
  New local web server entry point and route handling.
- `src/cb_qmt_ai/web/db_queries.py`
  New read-only SQLite query helpers for dates, overview, strategies, holdings, and executions.
- `src/cb_qmt_ai/web/page.py`
  New HTML generator for the browser page shell.
- `tests/web/test_db_queries.py`
  New tests for query helpers against a temporary SQLite database.
- `tests/web/test_app.py`
  New tests for HTTP endpoints and page response behavior.
- `README.md`
  Document how to start the local database browser.

### Task 1: Add the SQLite-backed query layer

**Files:**
- Create: `src/cb_qmt_ai/web/db_queries.py`
- Test: `tests/web/test_db_queries.py`

- [ ] **Step 1: Write the failing query tests**

```python
from pathlib import Path

from cb_qmt_ai.data.sqlite_store import SQLiteStore
from cb_qmt_ai.web.db_queries import list_run_dates, load_strategy_rows


def test_list_run_dates_returns_descending_dates(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / 'test.db')
    store.initialize_schema()
    store.upsert_strategy_run(...)

    assert list_run_dates(store.db_path) == ['2026-05-15', '2026-05-14']


def test_load_strategy_rows_orders_by_recommendation_score(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / 'test.db')
    store.initialize_schema()
    store.upsert_strategy_run(...)

    rows = load_strategy_rows(store.db_path, '2026-05-15')
    assert rows[0]['strategy_id'] == 'baseline_multi_factor'
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/web/test_db_queries.py -v`
Expected: FAIL because the web query module does not exist.

- [ ] **Step 3: Implement minimal query helpers**

```python
def list_run_dates(db_path: Path) -> list[str]: ...
def load_overview(db_path: Path, run_date: str) -> dict: ...
def load_strategy_rows(db_path: Path, run_date: str) -> list[dict]: ...
def load_holding_rows(db_path: Path, run_date: str, strategy_id: str) -> list[dict]: ...
def load_execution_rows(db_path: Path, run_date: str) -> list[dict]: ...
```

Each helper should open SQLite read-only, return plain Python structures, and gracefully return empty results when the database or date has no data.

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/web/test_db_queries.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/web/db_queries.py tests/web/test_db_queries.py
git commit -m "feat: add sqlite browser query layer"
```

### Task 2: Add the HTML shell for the browser page

**Files:**
- Create: `src/cb_qmt_ai/web/page.py`
- Test: `tests/web/test_app.py`

- [ ] **Step 1: Write the failing page-shell test**

```python
from cb_qmt_ai.web.page import build_page_html


def test_build_page_html_contains_main_sections() -> None:
    html = build_page_html()
    assert 'Database Browser' in html
    assert 'Run Date' in html
    assert 'Strategy Results' in html
    assert 'Execution Actions' in html
    assert '/api/dates' in html
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./.venv/bin/python -m pytest tests/web/test_app.py::test_build_page_html_contains_main_sections -v`
Expected: FAIL because `page.py` does not exist.

- [ ] **Step 3: Implement the page shell**

```python
def build_page_html() -> str:
    return """<!doctype html>
<html>...
<select id=\"run-date\"></select>
<select id=\"strategy-id\"></select>
<section id=\"overview\"></section>
<section id=\"strategy-results\"></section>
<section id=\"holdings\"></section>
<section id=\"executions\"></section>
<section id=\"db-stats\"></section>
<script>...</script>
</html>"""
```

The page should use plain JS to call `/api/dates`, `/api/overview`, `/api/strategies`, `/api/holdings`, and `/api/executions`.

- [ ] **Step 4: Run test to verify it passes**

Run: `./.venv/bin/python -m pytest tests/web/test_app.py::test_build_page_html_contains_main_sections -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/web/page.py tests/web/test_app.py
git commit -m "feat: add database browser page shell"
```

### Task 3: Add the local HTTP server and JSON endpoints

**Files:**
- Create: `src/cb_qmt_ai/web/app.py`
- Modify: `src/cb_qmt_ai/web/db_queries.py`
- Modify: `tests/web/test_app.py`

- [ ] **Step 1: Write the failing endpoint tests**

```python
from pathlib import Path

from cb_qmt_ai.web.app import create_handler_class


def test_dates_endpoint_returns_json(tmp_path: Path) -> None:
    ...
    assert response.status == 200
    assert payload['latest'] == '2026-05-15'


def test_overview_endpoint_returns_summary_and_db_stats(tmp_path: Path) -> None:
    ...
    assert payload['top_strategy_id'] == 'baseline_multi_factor'
    assert 'db_stats' in payload
```

Use a temporary HTTP server in the test, backed by a seeded SQLite file under `tmp_path`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/web/test_app.py -v`
Expected: FAIL because the server and routes do not exist.

- [ ] **Step 3: Implement the local server**

```python
def create_handler_class(db_path: Path): ...
def run_server(db_path: Path, host: str = '127.0.0.1', port: int = 8000) -> None: ...

def main() -> None:
    settings = Settings(base_dir=Path(__file__).resolve().parents[3])
    run_server(settings.sqlite_db_path)
```

Routes:
- `GET /`
- `GET /api/dates`
- `GET /api/overview?date=...`
- `GET /api/strategies?date=...`
- `GET /api/holdings?date=...&strategy_id=...`
- `GET /api/executions?date=...`

Return `application/json` for API routes and `text/html` for `/`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/web/test_app.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/web/app.py src/cb_qmt_ai/web/db_queries.py tests/web/test_app.py
git commit -m "feat: add local sqlite browser server"
```

### Task 4: Seed browser tests with realistic strategy/execution data

**Files:**
- Modify: `tests/web/test_db_queries.py`
- Modify: `tests/web/test_app.py`
- Modify: `tests/data/test_sqlite_store.py`

- [ ] **Step 1: Add shared SQLite seed helper in tests**

```python
def seed_browser_db(db_path: Path) -> None:
    store = SQLiteStore(db_path)
    store.initialize_schema()
    store.upsert_strategy_run(...)
    store.upsert_strategy_holding(...)
    store.upsert_strategy_recommendation(...)
    store.insert_execution_actions(...)
```

- [ ] **Step 2: Update tests to use the shared seed helper**

```python
def test_load_holding_rows_filters_by_strategy(...):
    seed_browser_db(db_path)
    rows = load_holding_rows(db_path, '2026-05-15', 'pure_double_low')
    assert len(rows) == 1
```

- [ ] **Step 3: Run browser test suite**

Run: `./.venv/bin/python -m pytest tests/web/test_db_queries.py tests/web/test_app.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add tests/web/test_db_queries.py tests/web/test_app.py tests/data/test_sqlite_store.py
git commit -m "test: seed realistic sqlite browser fixtures"
```

### Task 5: Document and verify the browser end-to-end

**Files:**
- Modify: `README.md`
- Test: `tests/web/test_db_queries.py`
- Test: `tests/web/test_app.py`

- [ ] **Step 1: Update README with launch instructions**

```markdown
## Database Browser

Start the local browser with:

```bash
PYTHONPATH=src python -m cb_qmt_ai.web.app
```

Then open `http://127.0.0.1:8000` to view SQLite-backed strategy results, holdings, execution actions, and database summary stats by run date.
```

- [ ] **Step 2: Run focused browser tests**

Run: `./.venv/bin/python -m pytest tests/web/test_db_queries.py tests/web/test_app.py -v`
Expected: PASS

- [ ] **Step 3: Run full test suite**

Run: `./.venv/bin/python -m pytest tests -v`
Expected: PASS

- [ ] **Step 4: Run daily workflow then launch browser**

Run:

```bash
PYTHONPATH=src ./.venv/bin/python -m cb_qmt_ai.cli
PYTHONPATH=src ./.venv/bin/python -m cb_qmt_ai.web.app
```

Expected: workflow completes with `status: ok`, server starts on `http://127.0.0.1:8000`, and the page shows data from SQLite for the latest run date.

- [ ] **Step 5: Open the page and smoke-check behavior**

Verify manually:
- latest date auto-selected
- strategy table populated
- holdings change when strategy selector changes
- execution table populated for latest date
- db stats show non-zero counts after the workflow run

- [ ] **Step 6: Commit**

```bash
git add README.md
git commit -m "docs: add sqlite database browser usage"
```
