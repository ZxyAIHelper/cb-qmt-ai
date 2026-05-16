# Sim Account And Strategy Health Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a self-contained daily simulation account loop that updates positions and account NAV from strategy targets, persists simulated trades and account state to SQLite, and surfaces strategy health metrics in the local database browser.

**Architecture:** Introduce a dedicated simulation engine layer that reads prior simulated account state, diffs it against the latest recommended portfolio, and emits filled or rejected simulated trades using a simple daily-fill model. Persist daily account snapshots, positions, trades, and strategy-health metrics to SQLite, then extend the browser query layer and page to present the new business-facing account and health views.

**Tech Stack:** Python 3.9, pandas, sqlite3, existing workflow/SQLite stack, plain HTML/CSS/JS, pytest.

---

## File Structure

- `src/cb_qmt_ai/data/sqlite_store.py`
  Extend schema and repository methods for simulated account, positions, trades, and health tables.
- `src/cb_qmt_ai/sim/account_engine.py`
  New simulation engine for portfolio diffing, fills, position updates, and NAV calculation.
- `src/cb_qmt_ai/sim/health.py`
  New health-metric helpers for backtest-vs-sim comparisons and status assignment.
- `src/cb_qmt_ai/workflow/run_daily.py`
  Invoke the sim engine after target portfolio generation and persist results.
- `src/cb_qmt_ai/web/db_queries.py`
  Add read helpers for account summary, positions, and health status.
- `src/cb_qmt_ai/web/page.py`
  Add account and health sections to the browser page.
- `tests/data/test_sqlite_store.py`
  Extend seed data and repository tests for new tables.
- `tests/sim/test_account_engine.py`
  New tests for simulation fills, account updates, and carry-forward state.
- `tests/sim/test_health.py`
  New tests for health metrics and status thresholds.
- `tests/web/test_db_queries.py`
  Extend browser query tests for sim data.
- `tests/web/test_app.py`
  Extend browser page tests for new Chinese sections.
- `tests/workflow/test_run_daily.py`
  Extend workflow tests to assert sim account persistence.
- `README.md`
  Document the simulation account and browser additions.

### Task 1: Extend SQLite schema for simulation account data

**Files:**
- Modify: `src/cb_qmt_ai/data/sqlite_store.py`
- Modify: `tests/data/test_sqlite_store.py`

- [ ] **Step 1: Write the failing schema/account tests**

```python
def test_sqlite_store_initializes_sim_tables(tmp_path: Path) -> None:
    ...
    assert {'sim_account', 'sim_position', 'sim_trade', 'strategy_health'}.issubset(tables)


def test_upsert_sim_account_and_positions(tmp_path: Path) -> None:
    ...
    store.upsert_sim_account(...)
    store.upsert_sim_positions(...)
    assert len(store.read_sim_account('2026-05-16')) == 1
    assert len(store.read_sim_positions('2026-05-16', 'default_sim')) == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py -k "sim_" -v`
Expected: FAIL because the new tables and methods do not exist.

- [ ] **Step 3: Add schema and repository methods**

```python
CREATE TABLE IF NOT EXISTS sim_account (...)
CREATE TABLE IF NOT EXISTS sim_position (...)
CREATE TABLE IF NOT EXISTS sim_trade (...)
CREATE TABLE IF NOT EXISTS strategy_health (...)
```

Add methods:

```python
def upsert_sim_account(self, frame: pd.DataFrame) -> int: ...
def upsert_sim_positions(self, frame: pd.DataFrame) -> int: ...
def insert_sim_trades(self, frame: pd.DataFrame) -> int: ...
def upsert_strategy_health(self, frame: pd.DataFrame) -> int: ...
def read_sim_account(self, run_date: str) -> pd.DataFrame: ...
def read_sim_positions(self, run_date: str, account_id: str) -> pd.DataFrame: ...
def read_sim_trades(self, run_date: str, account_id: str) -> pd.DataFrame: ...
def read_strategy_health(self, run_date: str) -> pd.DataFrame: ...
def read_latest_sim_account_before(self, run_date: str, account_id: str) -> pd.DataFrame: ...
def read_latest_sim_positions_before(self, run_date: str, account_id: str) -> pd.DataFrame: ...
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/data/test_sqlite_store.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/data/sqlite_store.py tests/data/test_sqlite_store.py
git commit -m "feat: add sim account sqlite schema"
```

### Task 2: Implement the daily simulation account engine

**Files:**
- Create: `src/cb_qmt_ai/sim/account_engine.py`
- Create: `tests/sim/test_account_engine.py`

- [ ] **Step 1: Write the failing simulation-engine tests**

```python
from cb_qmt_ai.sim.account_engine import run_sim_account_day


def test_run_sim_account_day_initializes_and_buys_targets() -> None:
    ...
    assert account['cash'] < 100000
    assert len(trades) == 2
    assert all(trade['status'] == 'filled' for trade in trades)


def test_run_sim_account_day_sells_old_position_before_buying() -> None:
    ...
    assert any(trade['side'] == 'SELL' for trade in trades)
    assert positions['118018']['quantity'] == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/sim/test_account_engine.py -v`
Expected: FAIL because the sim engine module does not exist.

- [ ] **Step 3: Implement a minimal simulation engine**

```python
def run_sim_account_day(
    run_date: str,
    account_id: str,
    initial_cash: float,
    prior_account: pd.DataFrame,
    prior_positions: pd.DataFrame,
    target_positions: pd.DataFrame,
) -> SimDayResult:
    ...
```

Behavior:
- initialize from prior account or starting cash
- diff prior positions vs targets
- sell first, then buy
- fill buys if cash allows, otherwise reject or scale down
- compute end-of-day market value and NAV using the target close prices

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/sim/test_account_engine.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/sim/account_engine.py tests/sim/test_account_engine.py
git commit -m "feat: add daily sim account engine"
```

### Task 3: Implement strategy health metrics and status rules

**Files:**
- Create: `src/cb_qmt_ai/sim/health.py`
- Create: `tests/sim/test_health.py`

- [ ] **Step 1: Write the failing health tests**

```python
from cb_qmt_ai.sim.health import build_strategy_health_frame


def test_build_strategy_health_frame_marks_strategy_normal_when_gap_small() -> None:
    ...
    assert frame.loc[0, 'health_status'] == '正常'


def test_build_strategy_health_frame_marks_strategy_observe_when_gap_large() -> None:
    ...
    assert frame.loc[0, 'health_status'] == '观察'
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/sim/test_health.py -v`
Expected: FAIL because the health module does not exist.

- [ ] **Step 3: Implement minimal health evaluation**

```python
def build_strategy_health_frame(
    run_date: str,
    strategy_metrics: pd.DataFrame,
    sim_account_history: pd.DataFrame,
    sim_trade_history: pd.DataFrame,
) -> pd.DataFrame:
    ...
```

Initial rules:
- use a 20-day window when enough rows exist, otherwise use available rows
- compute `recent_20d_backtest_return`
- compute `recent_20d_sim_return`
- compute `return_gap`
- compute fill rate from `sim_trade`
- assign `正常 / 观察 / 暂停` with simple thresholds

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/sim/test_health.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/sim/health.py tests/sim/test_health.py
git commit -m "feat: add strategy health evaluation"
```

### Task 4: Wire simulation account and health into the daily workflow

**Files:**
- Modify: `src/cb_qmt_ai/workflow/run_daily.py`
- Modify: `tests/workflow/test_run_daily.py`

- [ ] **Step 1: Write the failing workflow persistence tests**

```python
def test_run_daily_workflow_persists_sim_account_and_positions(tmp_path: Path, monkeypatch) -> None:
    summary = run_daily_workflow(base_dir=tmp_path)
    ...
    assert sim_account_count == 1
    assert sim_position_count >= 1
    assert sim_trade_count >= 1
    assert strategy_health_count == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./.venv/bin/python -m pytest tests/workflow/test_run_daily.py::test_run_daily_workflow_persists_sim_account_and_positions -v`
Expected: FAIL because workflow does not yet run the sim engine.

- [ ] **Step 3: Implement workflow integration**

```python
prior_account = store.read_latest_sim_account_before(run_date, 'default_sim')
prior_positions = store.read_latest_sim_positions_before(run_date, 'default_sim')
sim_result = run_sim_account_day(...)
store.upsert_sim_account(sim_result.account_frame)
store.upsert_sim_positions(sim_result.positions_frame)
store.insert_sim_trades(sim_result.trades_frame)
health_frame = build_strategy_health_frame(...)
store.upsert_strategy_health(health_frame)
```

Keep existing `execution_action` writes, but make them reflect the simulated trades emitted by the engine rather than only portfolio intent.

- [ ] **Step 4: Run workflow tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/workflow/test_run_daily.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/workflow/run_daily.py tests/workflow/test_run_daily.py
git commit -m "feat: wire sim account into daily workflow"
```

### Task 5: Surface sim account and health in the browser queries and page

**Files:**
- Modify: `src/cb_qmt_ai/web/db_queries.py`
- Modify: `src/cb_qmt_ai/web/page.py`
- Modify: `tests/web/test_db_queries.py`
- Modify: `tests/web/test_app.py`

- [ ] **Step 1: Write the failing browser tests**

```python
def test_load_sim_account_overview_returns_nav_and_cash(tmp_path: Path) -> None:
    ...
    assert overview['sim_account']['nav'] == 1.02


def test_build_page_html_contains_sim_sections() -> None:
    html = build_page_html()
    assert '模拟账户' in html
    assert '策略健康度' in html
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m pytest tests/web/test_db_queries.py tests/web/test_app.py -v`
Expected: FAIL because sim-account browser data is not yet exposed.

- [ ] **Step 3: Implement browser query helpers and page sections**

Add query helpers:

```python
def load_sim_account(db_path: Path, run_date: str, account_id: str = 'default_sim') -> dict: ...
def load_sim_positions(db_path: Path, run_date: str, account_id: str = 'default_sim') -> list[dict]: ...
def load_strategy_health_rows(db_path: Path, run_date: str) -> list[dict]: ...
```

Update `/api/overview` to include sim-account summary and add:
- `/api/sim_positions?date=...`
- `/api/health?date=...`

Update page sections to show:
- 模拟账户摘要
- 模拟持仓
- 策略健康度

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m pytest tests/web/test_db_queries.py tests/web/test_app.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/web/db_queries.py src/cb_qmt_ai/web/page.py tests/web/test_db_queries.py tests/web/test_app.py
git commit -m "feat: expose sim account and strategy health in browser"
```

### Task 6: Document and verify end-to-end behavior

**Files:**
- Modify: `README.md`
- Test: `tests/sim/test_account_engine.py`
- Test: `tests/sim/test_health.py`
- Test: `tests/workflow/test_run_daily.py`
- Test: `tests/web/test_db_queries.py`
- Test: `tests/web/test_app.py`

- [ ] **Step 1: Update README with sim-account behavior**

```markdown
## Simulation Account

The workflow now maintains a local simulated account in SQLite.

It tracks:
- cash
- positions
- simulated trades
- account NAV
- strategy health status
```

- [ ] **Step 2: Run focused simulation/browser tests**

Run: `./.venv/bin/python -m pytest tests/sim/test_account_engine.py tests/sim/test_health.py tests/web/test_db_queries.py tests/web/test_app.py -v`
Expected: PASS

- [ ] **Step 3: Run full test suite**

Run: `./.venv/bin/python -m pytest tests -v`
Expected: PASS

- [ ] **Step 4: Run live workflow and inspect SQLite rows**

Run: `PYTHONPATH=src ./.venv/bin/python -m cb_qmt_ai.cli`
Expected: `status: ok` and non-zero rows in `sim_account`, `sim_position`, `sim_trade`, and `strategy_health`.

- [ ] **Step 5: Launch browser and smoke-check sim sections**

Run: `PYTHONPATH=src ./.venv/bin/python -m cb_qmt_ai.web.app`
Verify:
- 模拟账户摘要显示数值
- 模拟持仓有记录
- 策略健康度表显示状态

- [ ] **Step 6: Commit**

```bash
git add README.md
git commit -m "docs: document sim account and health workflow"
```
