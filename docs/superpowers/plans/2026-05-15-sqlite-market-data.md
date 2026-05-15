# SQLite Market Data Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a SQLite-backed market data store with first-load/full history, daily incremental updates, strategy-result persistence, and execution-action persistence while keeping existing CSV/HTML outputs working.

**Architecture:** Introduce a dedicated SQLite repository layer under `src/cb_qmt_ai/data/` that owns schema creation, upsert operations, and historical read APIs. Update the daily workflow so it writes the daily bond snapshot, incrementally maintains bond/stock history tables, then reads history back from SQLite as the primary source before running the existing strategy and reporting pipeline.

**Tech Stack:** Python 3.9, `sqlite3`, pandas, pytest, existing AKShare client, existing workflow/reporting stack.

---

## File Structure

- `src/cb_qmt_ai/config.py`
  Add database path settings and any small config constants for incremental backfill windows.
- `src/cb_qmt_ai/data/sqlite_store.py`
  New SQLite repository for schema creation, upserts, latest-date lookups, and bulk reads.
- `src/cb_qmt_ai/data/history_cache.py`
  New orchestration layer that decides full-load vs incremental update and bridges AKShare data into SQLite tables.
- `src/cb_qmt_ai/data/repository.py`
  Keep CSV helpers; optionally add small helpers if needed, but avoid mixing SQLite logic into this file.
- `src/cb_qmt_ai/data/akshare_client.py`
  Extend fetch APIs as needed to support shorter incremental windows and normalized OHLCV columns.
- `src/cb_qmt_ai/workflow/run_daily.py`
  Switch workflow to write snapshot to SQLite, sync histories, read histories back from SQLite, and persist strategy/execution records.
- `tests/data/test_sqlite_store.py`
  New schema/upsert/read tests for SQLite store.
- `tests/data/test_history_cache.py`
  New tests for first-load vs incremental update behavior.
- `tests/workflow/test_run_daily.py`
  Extend workflow tests to cover SQLite integration and strategy-result persistence.
- `README.md`
  Document the SQLite database path, table responsibilities, and daily data flow.

### Task 1: Add SQLite configuration and schema store

**Files:**
- Modify: `src/cb_qmt_ai/config.py`
- Create: `src/cb_qmt_ai/data/sqlite_store.py`
- Test: `tests/data/test_sqlite_store.py`

- [ ] **Step 1: Write the failing schema test**

```python
from pathlib import Path
import sqlite3

from cb_qmt_ai.config import Settings
from cb_qmt_ai.data.sqlite_store import SQLiteStore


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
        'bond_daily',
        'stock_daily',
        'bond_snapshot',
        'workflow_run',
        'strategy_run',
        'strategy_holding',
        'strategy_recommendation',
        'execution_action',
    }.issubset(tables)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py::test_sqlite_store_initializes_all_tables -v`
Expected: FAIL with `ModuleNotFoundError` or missing `sqlite_db_path` / `SQLiteStore` implementation.

- [ ] **Step 3: Add minimal config support**

```python
class Settings(BaseModel):
    ...
    sqlite_relative_path: str = "data/sqlite/cb_qmt_ai.db"
    history_backfill_buffer_days: int = 5

    @property
    def sqlite_db_path(self) -> Path:
        return self.base_dir / self.sqlite_relative_path
```

- [ ] **Step 4: Implement minimal SQLiteStore schema creation**

```python
class SQLiteStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize_schema(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()
```

Include `CREATE TABLE IF NOT EXISTS` and unique indexes for all eight tables from the spec.

- [ ] **Step 5: Run test to verify it passes**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py::test_sqlite_store_initializes_all_tables -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/cb_qmt_ai/config.py src/cb_qmt_ai/data/sqlite_store.py tests/data/test_sqlite_store.py
git commit -m "feat: add sqlite schema store"
```

### Task 2: Add snapshot and history upsert/read APIs

**Files:**
- Modify: `src/cb_qmt_ai/data/sqlite_store.py`
- Test: `tests/data/test_sqlite_store.py`

- [ ] **Step 1: Write failing upsert/read tests**

```python
import pandas as pd


def test_upsert_bond_snapshot_replaces_same_day_rows(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / 'test.db')
    store.initialize_schema()
    first = pd.DataFrame([
        {'snapshot_date': '2026-05-15', 'bond_symbol': '118018', 'bond_name': 'A', 'source': 'live', 'updated_at': '2026-05-15T10:00:00'}
    ])
    second = pd.DataFrame([
        {'snapshot_date': '2026-05-15', 'bond_symbol': '118018', 'bond_name': 'B', 'source': 'live', 'updated_at': '2026-05-15T10:05:00'}
    ])

    store.upsert_bond_snapshot(first)
    store.upsert_bond_snapshot(second)

    rows = store.read_bond_snapshot('2026-05-15')
    assert rows.loc[0, 'bond_name'] == 'B'


def test_get_latest_bond_trade_date_returns_max_date(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / 'test.db')
    store.initialize_schema()
    frame = pd.DataFrame([
        {'bond_symbol': '118018', 'trade_date': '2026-05-14', 'close': 100.0, 'source': 'live', 'updated_at': '2026-05-15T10:00:00'},
        {'bond_symbol': '118018', 'trade_date': '2026-05-15', 'close': 101.0, 'source': 'live', 'updated_at': '2026-05-15T10:00:00'},
    ])

    store.upsert_bond_daily(frame)

    assert store.get_latest_bond_trade_date('118018') == '2026-05-15'
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py -k "snapshot or latest_bond_trade_date" -v`
Expected: FAIL because upsert/read helpers do not exist yet.

- [ ] **Step 3: Implement snapshot and history APIs**

```python
class SQLiteStore:
    ...
    def upsert_bond_snapshot(self, frame: pd.DataFrame) -> int: ...
    def upsert_bond_daily(self, frame: pd.DataFrame) -> int: ...
    def upsert_stock_daily(self, frame: pd.DataFrame) -> int: ...
    def get_latest_bond_trade_date(self, bond_symbol: str) -> str | None: ...
    def get_latest_stock_trade_date(self, stock_symbol: str) -> str | None: ...
    def read_bond_daily(self, bond_symbols: list[str]) -> pd.DataFrame: ...
    def read_stock_daily(self, stock_symbols: list[str]) -> pd.DataFrame: ...
    def read_bond_snapshot(self, snapshot_date: str) -> pd.DataFrame: ...
```

Normalize string code columns and use `INSERT ... ON CONFLICT DO UPDATE` for idempotency.

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/data/sqlite_store.py tests/data/test_sqlite_store.py
git commit -m "feat: add sqlite upsert and read apis"
```

### Task 3: Add history-cache orchestration for first-load and incremental updates

**Files:**
- Create: `src/cb_qmt_ai/data/history_cache.py`
- Modify: `src/cb_qmt_ai/data/akshare_client.py`
- Test: `tests/data/test_history_cache.py`

- [ ] **Step 1: Write the failing history-cache tests**

```python
import pandas as pd

from cb_qmt_ai.data.history_cache import sync_bond_histories


def test_sync_bond_histories_full_load_when_symbol_missing(tmp_path: Path) -> None:
    ...
    assert inserted_rows == 2
    assert store.get_latest_bond_trade_date('118018') == '2026-05-15'


def test_sync_bond_histories_incremental_load_only_adds_new_dates(tmp_path: Path) -> None:
    ...
    assert inserted_rows == 1
    rows = store.read_bond_daily(['118018'])
    assert rows['trade_date'].tolist() == ['2026-05-14', '2026-05-15']
```

Use a small fake client object with deterministic `fetch_histories()` output so the tests do not hit network.

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/data/test_history_cache.py -v`
Expected: FAIL because `history_cache.py` does not exist.

- [ ] **Step 3: Add minimal normalization in AKShare client**

```python
def _fetch_bond_daily(self, symbol: str) -> pd.DataFrame:
    history = ak.bond_zh_hs_cov_daily(symbol=self._normalize_symbol(symbol)).copy()
    return pd.DataFrame(
        {
            'trade_date': pd.to_datetime(history['date'], errors='coerce').dt.strftime('%Y-%m-%d'),
            'open': pd.to_numeric(history.get('open'), errors='coerce'),
            'high': pd.to_numeric(history.get('high'), errors='coerce'),
            'low': pd.to_numeric(history.get('low'), errors='coerce'),
            'close': pd.to_numeric(history.get('close'), errors='coerce'),
            'volume': pd.to_numeric(history.get('volume'), errors='coerce'),
        }
    )
```

Apply the same normalization pattern to stock history so the cache layer writes consistent schemas.

- [ ] **Step 4: Implement cache sync helpers**

```python
def sync_bond_histories(store: SQLiteStore, client: AKShareClient, bond_symbols: list[str], history_days: int, buffer_days: int) -> int:
    ...


def sync_stock_histories(store: SQLiteStore, client: AKShareClient, stock_symbols: list[str], history_days: int, buffer_days: int) -> int:
    ...
```

Behavior:
- missing symbol => fetch full history window and upsert
- existing symbol => fetch a short refresh window anchored by `buffer_days`
- return total rows written for workflow diagnostics

- [ ] **Step 5: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/data/test_history_cache.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/cb_qmt_ai/data/akshare_client.py src/cb_qmt_ai/data/history_cache.py tests/data/test_history_cache.py
git commit -m "feat: add incremental history cache sync"
```

### Task 4: Switch workflow to SQLite-first historical reads

**Files:**
- Modify: `src/cb_qmt_ai/workflow/run_daily.py`
- Modify: `src/cb_qmt_ai/data/sqlite_store.py`
- Modify: `src/cb_qmt_ai/data/history_cache.py`
- Test: `tests/workflow/test_run_daily.py`

- [ ] **Step 1: Write the failing workflow test**

```python
def test_run_daily_workflow_reads_histories_from_sqlite_after_sync(tmp_path: Path, monkeypatch) -> None:
    summary = run_daily_workflow(base_dir=tmp_path)
    assert Path(summary['report_page_path']).exists()
    assert Path(tmp_path / 'data/sqlite/cb_qmt_ai.db').exists()
```

Patch the client and cache layer in the test so it seeds SQLite deterministically and proves the workflow completes from the stored data path.

- [ ] **Step 2: Run test to verify it fails**

Run: `./.venv/bin/python -m pytest tests/workflow/test_run_daily.py::test_run_daily_workflow_reads_histories_from_sqlite_after_sync -v`
Expected: FAIL because workflow does not yet initialize or use SQLite history store.

- [ ] **Step 3: Implement SQLite-first workflow path**

```python
store = SQLiteStore(settings.sqlite_db_path)
store.initialize_schema()
store.upsert_bond_snapshot(snapshot_frame)
sync_bond_histories(...)
sync_stock_histories(...)
histories = build_bond_history_map(store.read_bond_daily(bond_symbols))
stock_histories = build_stock_history_map(store.read_stock_daily(stock_symbols))
```

Also write a `workflow_run` row at start/end with inserted-row counters and status.

- [ ] **Step 4: Run workflow tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/workflow/test_run_daily.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/workflow/run_daily.py src/cb_qmt_ai/data/sqlite_store.py src/cb_qmt_ai/data/history_cache.py tests/workflow/test_run_daily.py
git commit -m "feat: use sqlite as primary workflow history source"
```

### Task 5: Persist strategy results and execution actions to SQLite

**Files:**
- Modify: `src/cb_qmt_ai/data/sqlite_store.py`
- Modify: `src/cb_qmt_ai/workflow/run_daily.py`
- Test: `tests/data/test_sqlite_store.py`
- Test: `tests/workflow/test_run_daily.py`

- [ ] **Step 1: Write the failing persistence tests**

```python
def test_upsert_strategy_results_and_recommendations(tmp_path: Path) -> None:
    ...
    assert len(store.read_strategy_run('2026-05-15')) == 1
    assert len(store.read_strategy_holding('2026-05-15', 'pure_double_low')) == 1
    assert len(store.read_strategy_recommendations('2026-05-15')) == 1


def test_upsert_execution_actions(tmp_path: Path) -> None:
    ...
    assert rows.loc[0, 'status'] == 'submitted'
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py -k "strategy or execution" -v`
Expected: FAIL because strategy/execution persistence helpers do not exist.

- [ ] **Step 3: Implement result persistence APIs and workflow writes**

```python
class SQLiteStore:
    ...
    def upsert_strategy_run(self, frame: pd.DataFrame) -> int: ...
    def upsert_strategy_holding(self, frame: pd.DataFrame) -> int: ...
    def upsert_strategy_recommendation(self, frame: pd.DataFrame) -> int: ...
    def insert_execution_actions(self, frame: pd.DataFrame) -> int: ...
```

In `run_daily.py`, write:
- all strategy metrics to `strategy_run`
- all recommended holdings to `strategy_holding`
- final top-N ranking to `strategy_recommendation`
- simulated order rows to `execution_action`

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py tests/workflow/test_run_daily.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/data/sqlite_store.py src/cb_qmt_ai/workflow/run_daily.py tests/data/test_sqlite_store.py tests/workflow/test_run_daily.py
git commit -m "feat: persist strategy and execution records to sqlite"
```

### Task 6: Document the SQLite workflow and verify end-to-end

**Files:**
- Modify: `README.md`
- Test: `tests/data/test_sqlite_store.py`
- Test: `tests/data/test_history_cache.py`
- Test: `tests/workflow/test_run_daily.py`

- [ ] **Step 1: Update README with SQLite behavior**

```markdown
## SQLite Cache

The project now stores market data and strategy outputs in `data/sqlite/cb_qmt_ai.db`.

- `bond_snapshot`: daily bond universe snapshots
- `bond_daily`: bond OHLCV history
- `stock_daily`: stock OHLCV history
- `strategy_run`: per-strategy metrics per run
- `strategy_holding`: recommended holdings per strategy
- `strategy_recommendation`: daily top-ranked strategies
- `execution_action`: simulated or broker execution records

The workflow reads history from SQLite first and only fetches missing data from AKShare.
```

- [ ] **Step 2: Run focused SQLite test suite**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py tests/data/test_history_cache.py tests/workflow/test_run_daily.py -v`
Expected: PASS

- [ ] **Step 3: Run full test suite**

Run: `./.venv/bin/python -m pytest tests -v`
Expected: PASS

- [ ] **Step 4: Run live workflow end-to-end**

Run: `PYTHONPATH=src ./.venv/bin/python -m cb_qmt_ai.cli`
Expected: `status: ok` and a populated `data/sqlite/cb_qmt_ai.db` alongside refreshed CSV/HTML outputs.

- [ ] **Step 5: Inspect SQLite contents manually**

Run:

```bash
sqlite3 data/sqlite/cb_qmt_ai.db ".tables"
sqlite3 data/sqlite/cb_qmt_ai.db "select count(*) from bond_snapshot;"
sqlite3 data/sqlite/cb_qmt_ai.db "select count(*) from bond_daily;"
sqlite3 data/sqlite/cb_qmt_ai.db "select count(*) from strategy_run;"
```

Expected: required tables exist and have non-zero row counts after the live run.

- [ ] **Step 6: Commit**

```bash
git add README.md
git commit -m "docs: document sqlite market data workflow"
```
