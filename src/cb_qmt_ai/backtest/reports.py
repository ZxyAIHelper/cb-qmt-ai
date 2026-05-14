from __future__ import annotations

from pathlib import Path

import pandas as pd


def write_equity_report(base_path: Path, equity_curve: pd.DataFrame) -> Path:
    base_path.parent.mkdir(parents=True, exist_ok=True)
    equity_curve.to_csv(base_path, index=False)
    return base_path

