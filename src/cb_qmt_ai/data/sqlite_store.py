from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path

import pandas as pd


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS bond_daily (
    bond_symbol TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume REAL,
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (bond_symbol, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_bond_daily_trade_date
ON bond_daily (trade_date);

CREATE TABLE IF NOT EXISTS stock_daily (
    stock_symbol TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume REAL,
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (stock_symbol, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_stock_daily_trade_date
ON stock_daily (trade_date);

CREATE TABLE IF NOT EXISTS bond_snapshot (
    snapshot_date TEXT NOT NULL,
    bond_symbol TEXT NOT NULL,
    spot_symbol TEXT,
    bond_name TEXT,
    stock_symbol TEXT,
    cb_close REAL,
    convert_premium_rate REAL,
    transfer_value REAL,
    transfer_price REAL,
    amount REAL,
    redeem_status TEXT,
    redeem_count TEXT,
    remaining_size REAL,
    listing_date TEXT,
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (snapshot_date, bond_symbol)
);

CREATE INDEX IF NOT EXISTS idx_bond_snapshot_bond_symbol
ON bond_snapshot (bond_symbol);

CREATE INDEX IF NOT EXISTS idx_bond_snapshot_stock_symbol
ON bond_snapshot (stock_symbol);

CREATE TABLE IF NOT EXISTS workflow_run (
    run_id TEXT PRIMARY KEY,
    run_date TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    source TEXT,
    snapshot_rows INTEGER,
    bond_symbols_maintained INTEGER,
    stock_symbols_maintained INTEGER,
    bond_daily_rows_inserted INTEGER,
    stock_daily_rows_inserted INTEGER,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS strategy_run (
    run_date TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    strategy_name TEXT NOT NULL,
    style_tag TEXT NOT NULL,
    recommendation_score REAL,
    annualized_return REAL,
    max_drawdown REAL,
    annualized_volatility REAL,
    sharpe_ratio REAL,
    recent_3m_return REAL,
    recent_6m_return REAL,
    selected_count INTEGER,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_date, strategy_id)
);

CREATE TABLE IF NOT EXISTS strategy_holding (
    run_date TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    bond_symbol TEXT NOT NULL,
    bond_name TEXT,
    target_weight REAL,
    price REAL,
    score REAL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_date, strategy_id, bond_symbol)
);

CREATE TABLE IF NOT EXISTS strategy_recommendation (
    run_date TEXT NOT NULL,
    rank_no INTEGER NOT NULL,
    strategy_id TEXT NOT NULL,
    strategy_name TEXT NOT NULL,
    recommendation_score REAL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_date, rank_no)
);

CREATE TABLE IF NOT EXISTS execution_action (
    run_date TEXT NOT NULL,
    strategy_id TEXT,
    bond_symbol TEXT NOT NULL,
    action_type TEXT NOT NULL,
    side TEXT NOT NULL,
    price REAL,
    quantity INTEGER,
    status TEXT NOT NULL,
    broker_order_id TEXT,
    message TEXT,
    created_at TEXT NOT NULL
);
"""


class SQLiteStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize_schema(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()

    def upsert_bond_snapshot(self, frame: pd.DataFrame) -> int:
        return self._upsert_frame(
            table="bond_snapshot",
            frame=frame,
            key_columns=["snapshot_date", "bond_symbol"],
        )

    def upsert_bond_daily(self, frame: pd.DataFrame) -> int:
        return self._upsert_frame(
            table="bond_daily",
            frame=frame,
            key_columns=["bond_symbol", "trade_date"],
        )

    def upsert_stock_daily(self, frame: pd.DataFrame) -> int:
        return self._upsert_frame(
            table="stock_daily",
            frame=frame,
            key_columns=["stock_symbol", "trade_date"],
        )

    def get_latest_bond_trade_date(self, bond_symbol: str) -> str | None:
        query = "SELECT MAX(trade_date) FROM bond_daily WHERE bond_symbol = ?"
        return self._read_scalar(query, [str(bond_symbol)])

    def get_latest_stock_trade_date(self, stock_symbol: str) -> str | None:
        query = "SELECT MAX(trade_date) FROM stock_daily WHERE stock_symbol = ?"
        return self._read_scalar(query, [str(stock_symbol)])

    def read_bond_snapshot(self, snapshot_date: str) -> pd.DataFrame:
        return self._read_frame(
            "SELECT * FROM bond_snapshot WHERE snapshot_date = ? ORDER BY bond_symbol",
            [snapshot_date],
        )

    def read_bond_daily(self, bond_symbols: list[str]) -> pd.DataFrame:
        return self._read_by_symbols(
            table="bond_daily",
            symbol_column="bond_symbol",
            symbols=bond_symbols,
            order_by="bond_symbol, trade_date",
        )

    def read_stock_daily(self, stock_symbols: list[str]) -> pd.DataFrame:
        return self._read_by_symbols(
            table="stock_daily",
            symbol_column="stock_symbol",
            symbols=stock_symbols,
            order_by="stock_symbol, trade_date",
        )

    def upsert_strategy_run(self, frame: pd.DataFrame) -> int:
        return self._upsert_frame(
            table="strategy_run",
            frame=frame,
            key_columns=["run_date", "strategy_id"],
        )

    def upsert_strategy_holding(self, frame: pd.DataFrame) -> int:
        return self._upsert_frame(
            table="strategy_holding",
            frame=frame,
            key_columns=["run_date", "strategy_id", "bond_symbol"],
        )

    def upsert_strategy_recommendation(self, frame: pd.DataFrame) -> int:
        return self._upsert_frame(
            table="strategy_recommendation",
            frame=frame,
            key_columns=["run_date", "rank_no"],
        )

    def insert_execution_actions(self, frame: pd.DataFrame) -> int:
        if frame.empty:
            return 0
        normalized = frame.where(pd.notna(frame), None).copy()
        columns = [str(column) for column in normalized.columns]
        rows = [tuple(row[column] for column in columns) for row in normalized.to_dict("records")]
        placeholders = ", ".join("?" for _ in columns)
        sql = f"INSERT INTO execution_action ({', '.join(columns)}) VALUES ({placeholders})"
        with self._connect() as conn:
            conn.executemany(sql, rows)
            conn.commit()
        return len(rows)

    def read_strategy_run(self, run_date: str) -> pd.DataFrame:
        return self._read_frame(
            "SELECT * FROM strategy_run WHERE run_date = ? ORDER BY strategy_id",
            [run_date],
        )

    def read_strategy_holding(self, run_date: str, strategy_id: str) -> pd.DataFrame:
        return self._read_frame(
            "SELECT * FROM strategy_holding WHERE run_date = ? AND strategy_id = ? ORDER BY bond_symbol",
            [run_date, strategy_id],
        )

    def read_strategy_recommendations(self, run_date: str) -> pd.DataFrame:
        return self._read_frame(
            "SELECT * FROM strategy_recommendation WHERE run_date = ? ORDER BY rank_no",
            [run_date],
        )

    def read_execution_actions(self, run_date: str) -> pd.DataFrame:
        return self._read_frame(
            "SELECT * FROM execution_action WHERE run_date = ? ORDER BY created_at, bond_symbol",
            [run_date],
        )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _upsert_frame(
        self,
        *,
        table: str,
        frame: pd.DataFrame,
        key_columns: list[str],
    ) -> int:
        if frame.empty:
            return 0

        normalized = frame.where(pd.notna(frame), None).copy()
        for column in normalized.columns:
            normalized[column] = normalized[column].map(_serialize_sql_value)
        columns = [str(column) for column in normalized.columns]
        rows = [tuple(row[column] for column in columns) for row in normalized.to_dict("records")]
        placeholders = ", ".join("?" for _ in columns)
        assignments = ", ".join(
            f"{column}=excluded.{column}"
            for column in columns
            if column not in key_columns
        )
        sql = (
            f"INSERT INTO {table} ({', '.join(columns)}) "
            f"VALUES ({placeholders}) "
            f"ON CONFLICT({', '.join(key_columns)}) DO UPDATE SET {assignments}"
        )
        with self._connect() as conn:
            conn.executemany(sql, rows)
            conn.commit()
        return len(rows)

    def _read_scalar(self, query: str, params: list[str]) -> str | None:
        with self._connect() as conn:
            row = conn.execute(query, params).fetchone()
        if row is None:
            return None
        return row[0]

    def _read_frame(self, query: str, params: list[str] | None = None) -> pd.DataFrame:
        with self._connect() as conn:
            frame = pd.read_sql_query(query, conn, params=params or [])
        for column in ("bond_symbol", "stock_symbol"):
            if column in frame.columns:
                frame[column] = frame[column].astype(str)
        return frame

    def _read_by_symbols(
        self,
        *,
        table: str,
        symbol_column: str,
        symbols: list[str],
        order_by: str,
    ) -> pd.DataFrame:
        if not symbols:
            return pd.DataFrame()
        normalized_symbols = [str(symbol) for symbol in symbols]
        placeholders = ", ".join("?" for _ in normalized_symbols)
        query = (
            f"SELECT * FROM {table} "
            f"WHERE {symbol_column} IN ({placeholders}) "
            f"ORDER BY {order_by}"
        )
        return self._read_frame(query, normalized_symbols)


def _serialize_sql_value(value: object) -> object:
    if isinstance(value, pd.Timestamp):
        if value.hour == 0 and value.minute == 0 and value.second == 0 and value.microsecond == 0:
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, datetime):
        if value.hour == 0 and value.minute == 0 and value.second == 0 and value.microsecond == 0:
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value
