from __future__ import annotations

from pathlib import Path

from cb_qmt_ai.workflow.run_daily import run_daily_workflow


def main() -> None:
    summary = run_daily_workflow(base_dir=Path(__file__).resolve().parents[2])
    print(summary)


if __name__ == "__main__":
    main()
