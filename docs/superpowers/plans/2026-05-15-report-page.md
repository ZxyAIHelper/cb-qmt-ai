# Report Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate a simple single-file HTML report that shows the strategy ranking and current recommended holdings from the latest workflow outputs.

**Architecture:** Add one Python report generator that reads the latest CSV outputs and emits a self-contained HTML file with embedded JSON data. Integrate that generator into the daily workflow so each run refreshes the page automatically.

**Tech Stack:** Python 3.9, pandas, pytest, existing workflow/report CSV outputs, vanilla HTML/CSS/JS

---

## File Structure

- Create: `src/cb_qmt_ai/reporting.py`
- Create: `tests/test_reporting.py`
- Modify: `src/cb_qmt_ai/workflow/run_daily.py`
- Modify: `tests/workflow/test_run_daily.py`

### Task 1: Add a self-contained HTML report generator

**Files:**
- Create: `src/cb_qmt_ai/reporting.py`
- Create: `tests/test_reporting.py`

- [ ] **Step 1: Write the failing tests for HTML generation**

```python
from pathlib import Path

import pandas as pd

from cb_qmt_ai.reporting import generate_report_page


def test_generate_report_page_writes_html_with_summary_and_tables(tmp_path: Path) -> None:
    metrics = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "strategy_name": "Pure Double Low",
                "style_tag": "defensive",
                "annualized_return": 0.17,
                "max_drawdown": -0.27,
                "annualized_volatility": 0.16,
                "sharpe_ratio": 1.09,
                "recent_3m_return": 0.26,
                "recent_6m_return": 0.44,
                "selected_count": 5,
            }
        ]
    )
    recommendations = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "strategy_name": "Pure Double Low",
                "recommendation_score": 0.81,
            }
        ]
    )
    holdings = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "symbol": "118041",
                "bond_name": "星球转债",
                "target_weight": 0.2,
                "price": 154.828,
                "score": 0.09,
            }
        ]
    )
    output_path = tmp_path / "report.html"

    generate_report_page(
        output_path=output_path,
        metrics=metrics,
        recommendations=recommendations,
        holdings=holdings,
        source="live",
    )

    html = output_path.read_text(encoding="utf-8")
    assert "Strategy Ranking" in html
    assert "Pure Double Low" in html
    assert "Recommended Holdings" in html
    assert "118041" in html
```

- [ ] **Step 2: Run the report test to verify the generator is missing**

Run: `./.venv/bin/python -m pytest tests/test_reporting.py -v`
Expected: FAIL with import error for `cb_qmt_ai.reporting`

- [ ] **Step 3: Implement a minimal single-file report generator**

```python
import json
from pathlib import Path

import pandas as pd


def generate_report_page(
    output_path: Path,
    metrics: pd.DataFrame,
    recommendations: pd.DataFrame,
    holdings: pd.DataFrame,
    source: str,
) -> Path:
    payload = {
        "source": source,
        "metrics": metrics.fillna("").to_dict("records"),
        "recommendations": recommendations.fillna("").to_dict("records"),
        "holdings": holdings.fillna("").to_dict("records"),
    }
    html = f\"\"\"<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>cb-qmt-ai Report</title>
  <style>/* simple readable styles */</style>
</head>
<body>
  <div id="app"></div>
  <script>window.REPORT_DATA = {json.dumps(payload, ensure_ascii=False)};</script>
  <script>/* minimal render + sorting + strategy selector */</script>
</body>
</html>
\"\"\"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path
```

- [ ] **Step 4: Run the report tests**

Run: `./.venv/bin/python -m pytest tests/test_reporting.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/cb_qmt_ai/reporting.py tests/test_reporting.py
git commit -m "feat: add static HTML strategy report generator"
```

### Task 2: Wire report generation into the daily workflow

**Files:**
- Modify: `src/cb_qmt_ai/workflow/run_daily.py`
- Modify: `tests/workflow/test_run_daily.py`

- [ ] **Step 1: Write the failing workflow test for report page output**

```python
def test_run_daily_workflow_writes_report_page(tmp_path: Path, monkeypatch) -> None:
    _install_stubbed_workflow(monkeypatch)

    summary = run_daily_workflow(base_dir=tmp_path)

    assert "report_page_path" in summary
    report_html = Path(summary["report_page_path"]).read_text(encoding="utf-8")
    assert "Strategy Ranking" in report_html
    assert "Recommended Holdings" in report_html
```

- [ ] **Step 2: Run the workflow report test to verify it fails**

Run: `./.venv/bin/python -m pytest tests/workflow/test_run_daily.py::test_run_daily_workflow_writes_report_page -v`
Expected: FAIL because `report_page_path` is not returned yet

- [ ] **Step 3: Generate the report page from workflow outputs**

```python
from cb_qmt_ai.reporting import generate_report_page

report_page_path = generate_report_page(
    output_path=base_dir / "data" / "reports" / "report.html",
    metrics=metrics_frame,
    recommendations=recommendations,
    holdings=recommended_holdings,
    source=bundle.source,
)
```

- [ ] **Step 4: Return the report path in the workflow summary**

```python
return {
    ...
    "report_page_path": str(report_page_path),
}
```

- [ ] **Step 5: Run workflow and related tests**

Run: `./.venv/bin/python -m pytest tests/workflow/test_run_daily.py tests/test_reporting.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/cb_qmt_ai/workflow/run_daily.py tests/workflow/test_run_daily.py
git commit -m "feat: generate static HTML report from workflow outputs"
```

### Task 3: Final verification with real workflow output

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update README with the HTML report output**

```markdown
- `data/reports/report.html`：本次运行生成的静态可视化报告页
```

- [ ] **Step 2: Run the full test suite**

Run: `./.venv/bin/python -m pytest tests -v`
Expected: PASS

- [ ] **Step 3: Run the live workflow**

Run: `PYTHONPATH=src ./.venv/bin/python -m cb_qmt_ai.cli`
Expected: exit cleanly and write `data/reports/report.html`

- [ ] **Step 4: Verify the generated report file exists and contains the expected sections**

Run: `python3 - <<'PY'\nfrom pathlib import Path\nhtml = Path('data/reports/report.html').read_text(encoding='utf-8')\nassert 'Strategy Ranking' in html\nassert 'Recommended Holdings' in html\nprint('ok')\nPY`
Expected: prints `ok`

- [ ] **Step 5: Commit**

```bash
git add README.md data/reports/report.html
git commit -m "docs: document generated report page"
```
