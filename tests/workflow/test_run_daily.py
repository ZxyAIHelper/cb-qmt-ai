from pathlib import Path

from cb_qmt_ai.workflow.run_daily import run_daily_workflow


def test_run_daily_workflow_returns_summary(tmp_path: Path) -> None:
    summary = run_daily_workflow(base_dir=tmp_path)

    assert summary["status"] == "ok"
    assert "signals_path" in summary
