from __future__ import annotations

from pathlib import Path

import pandas as pd


class DataRepository:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir

    def write_csv(self, relative_path: str, frame: pd.DataFrame) -> Path:
        path = self.base_dir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)
        return path

    def read_csv(self, relative_path: str) -> pd.DataFrame:
        frame = pd.read_csv(self.base_dir / relative_path)
        for column in ("symbol", "cb_symbol", "stock_symbol"):
            if column in frame.columns:
                frame[column] = frame[column].astype(str)
        return frame
