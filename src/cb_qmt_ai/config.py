from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    base_dir: Path
    sqlite_relative_path: str = "data/sqlite/cb_qmt_ai.db"
    history_backfill_buffer_days: int = 5
    min_amount: float = 1_000_000
    top_n: int = 10
    initial_cash: float = 100_000
    rebalance_count: int = 5
    backtest_years: int = 3
    max_universe_size: int = 20
    warmup_days: int = 20
    use_live_data: bool = True

    @property
    def sqlite_db_path(self) -> Path:
        return self.base_dir / self.sqlite_relative_path

    def ensure_directories(self) -> None:
        for relative in (
            Path("data/raw"),
            Path("data/processed"),
            Path("data/signals"),
            Path("data/reports"),
            Path("data/sqlite"),
        ):
            (self.base_dir / relative).mkdir(parents=True, exist_ok=True)
