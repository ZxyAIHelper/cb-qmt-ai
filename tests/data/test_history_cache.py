from pathlib import Path

import pandas as pd

from cb_qmt_ai.data.history_cache import sync_bond_histories
from cb_qmt_ai.data.sqlite_store import SQLiteStore


class FakeClient:
    def __init__(self, histories: dict[tuple[str, int], pd.DataFrame]) -> None:
        self.histories = histories
        self.calls: list[tuple[list[str], int]] = []

    def fetch_histories(self, symbols: list[str], lookback_days: int) -> dict[str, pd.DataFrame]:
        self.calls.append((symbols, lookback_days))
        result: dict[str, pd.DataFrame] = {}
        for symbol in symbols:
            result[symbol] = self.histories[(symbol, lookback_days)].copy()
        return result


def test_sync_bond_histories_full_load_when_symbol_missing(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()
    client = FakeClient(
        {
            (
                "118018",
                3,
            ): pd.DataFrame(
                [
                    {"trade_date": "2026-05-14", "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5, "volume": 1000},
                    {"trade_date": "2026-05-15", "open": 101.0, "high": 102.0, "low": 100.0, "close": 101.5, "volume": 1200},
                ]
            )
        }
    )

    inserted_rows = sync_bond_histories(
        store=store,
        client=client,
        bond_symbols=["118018"],
        history_days=3,
        buffer_days=2,
    )

    assert inserted_rows == 2
    assert client.calls == [(["118018"], 3)]
    assert store.get_latest_bond_trade_date("118018") == "2026-05-15"


def test_sync_bond_histories_incremental_load_only_adds_new_dates(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.db")
    store.initialize_schema()
    store.upsert_bond_daily(
        pd.DataFrame(
            [
                {
                    "bond_symbol": "118018",
                    "trade_date": "2026-05-14",
                    "open": 100.0,
                    "high": 101.0,
                    "low": 99.0,
                    "close": 100.5,
                    "volume": 1000,
                    "source": "seed",
                    "updated_at": "2026-05-15T10:00:00",
                }
            ]
        )
    )
    client = FakeClient(
        {
            (
                "118018",
                3,
            ): pd.DataFrame(
                [
                    {"trade_date": "2026-05-14", "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5, "volume": 1000},
                    {"trade_date": "2026-05-15", "open": 101.0, "high": 102.0, "low": 100.0, "close": 101.5, "volume": 1200},
                ]
            )
        }
    )

    inserted_rows = sync_bond_histories(
        store=store,
        client=client,
        bond_symbols=["118018"],
        history_days=10,
        buffer_days=2,
    )

    rows = store.read_bond_daily(["118018"])

    assert inserted_rows == 1
    assert client.calls == [(["118018"], 3)]
    assert rows["trade_date"].tolist() == ["2026-05-14", "2026-05-15"]
