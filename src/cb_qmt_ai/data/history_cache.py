from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd

from cb_qmt_ai.data.sqlite_store import SQLiteStore


def sync_bond_histories(
    *,
    store: SQLiteStore,
    client: Any,
    bond_symbols: list[str],
    history_days: int,
    buffer_days: int,
) -> int:
    total_inserted = 0
    for bond_symbol in sorted({str(symbol) for symbol in bond_symbols}):
        latest_trade_date = store.get_latest_bond_trade_date(bond_symbol)
        lookback_days = history_days if latest_trade_date is None else buffer_days + 1
        histories = client.fetch_histories([bond_symbol], lookback_days)
        history = histories.get(bond_symbol, pd.DataFrame())
        prepared = _prepare_bond_history_frame(history, bond_symbol)
        if latest_trade_date is not None and not prepared.empty:
            prepared = prepared[prepared["trade_date"] > latest_trade_date].reset_index(drop=True)
        total_inserted += store.upsert_bond_daily(prepared)
    return total_inserted


def sync_stock_histories(
    *,
    store: SQLiteStore,
    client: Any,
    stock_symbols: list[str],
    history_days: int,
    buffer_days: int,
) -> int:
    total_inserted = 0
    for stock_symbol in sorted({str(symbol) for symbol in stock_symbols}):
        latest_trade_date = store.get_latest_stock_trade_date(stock_symbol)
        lookback_days = history_days if latest_trade_date is None else buffer_days + 1
        histories = client.fetch_stock_histories([stock_symbol], lookback_days)
        history = histories.get(stock_symbol, pd.DataFrame())
        prepared = _prepare_stock_history_frame(history, stock_symbol)
        if latest_trade_date is not None and not prepared.empty:
            prepared = prepared[prepared["trade_date"] > latest_trade_date].reset_index(drop=True)
        total_inserted += store.upsert_stock_daily(prepared)
    return total_inserted


def _prepare_bond_history_frame(frame: pd.DataFrame, bond_symbol: str) -> pd.DataFrame:
    return _prepare_history_frame(frame=frame, symbol_column="bond_symbol", symbol=bond_symbol)


def _prepare_stock_history_frame(frame: pd.DataFrame, stock_symbol: str) -> pd.DataFrame:
    return _prepare_history_frame(frame=frame, symbol_column="stock_symbol", symbol=stock_symbol)


def _prepare_history_frame(
    *,
    frame: pd.DataFrame,
    symbol_column: str,
    symbol: str,
) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(
            columns=[symbol_column, "trade_date", "open", "high", "low", "close", "volume", "source", "updated_at"]
        )

    working = frame.copy()
    date_column = "trade_date" if "trade_date" in working.columns else "date"
    now = datetime.now().isoformat(timespec="seconds")
    prepared = pd.DataFrame(
        {
            symbol_column: str(symbol),
            "trade_date": pd.to_datetime(working[date_column], errors="coerce").dt.strftime("%Y-%m-%d"),
            "open": pd.to_numeric(working.get("open"), errors="coerce"),
            "high": pd.to_numeric(working.get("high"), errors="coerce"),
            "low": pd.to_numeric(working.get("low"), errors="coerce"),
            "close": pd.to_numeric(working.get("close"), errors="coerce"),
            "volume": pd.to_numeric(working.get("volume"), errors="coerce"),
            "source": "live",
            "updated_at": now,
        }
    )
    return (
        prepared.dropna(subset=["trade_date", "close"])
        .drop_duplicates(subset=["trade_date"], keep="last")
        .sort_values("trade_date")
        .reset_index(drop=True)
    )
