from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import akshare as ak
import pandas as pd


@dataclass
class SnapshotResult:
    universe: pd.DataFrame
    redeem: pd.DataFrame
    source: str


class AKShareClient:
    def fetch_snapshot(self) -> SnapshotResult:
        try:
            universe = self._fetch_universe_live()
            redeem = self._fetch_redeem_live()
            if self._is_snapshot_usable(universe, redeem):
                source = "live"
            else:
                universe = self._fallback_universe()
                redeem = self._fallback_redeem()
                source = "fallback_after_live"
        except Exception:
            universe = self._fallback_universe()
            redeem = self._fallback_redeem()
            source = "fallback"
        return SnapshotResult(universe=universe, redeem=redeem, source=source)

    def fetch_histories(self, symbols: Iterable[str], lookback_days: int) -> dict[str, pd.DataFrame]:
        histories: dict[str, pd.DataFrame] = {}
        for symbol in symbols:
            try:
                history = self._fetch_bond_daily(symbol).tail(lookback_days + 1).copy()
            except Exception:
                history = self._fallback_history(symbol, lookback_days + 1)
            history["symbol"] = symbol
            histories[symbol] = history
        return histories

    def fetch_stock_histories(self, symbols: Iterable[str], lookback_days: int) -> dict[str, pd.DataFrame]:
        histories: dict[str, pd.DataFrame] = {}
        end_date = pd.Timestamp.today().strftime("%Y%m%d")
        start_date = (pd.Timestamp.today() - pd.tseries.offsets.BDay(lookback_days + 30)).strftime("%Y%m%d")
        for symbol in symbols:
            symbol = str(symbol).zfill(6)
            try:
                history = ak.stock_zh_a_hist(
                    symbol=symbol,
                    period="daily",
                    start_date=start_date,
                    end_date=end_date,
                    adjust="qfq",
                ).tail(lookback_days + 1).copy()
                history = pd.DataFrame(
                    {
                        "date": pd.to_datetime(history["日期"], errors="coerce").dt.strftime("%Y-%m-%d"),
                        "close": pd.to_numeric(history["收盘"], errors="coerce"),
                        "volume": pd.to_numeric(history["成交量"], errors="coerce"),
                    }
                )
            except Exception:
                history = self._fallback_stock_history(symbol, lookback_days + 1)
            histories[symbol] = history
        return histories

    def _fetch_universe_live(self) -> pd.DataFrame:
        info = ak.bond_zh_cov_info()
        spot = ak.bond_zh_hs_cov_spot()

        info_frame = pd.DataFrame(
            {
                "symbol": info["SECURITY_CODE"].astype(str),
                "stock_symbol": info["CONVERT_STOCK_CODE"].astype(str),
                "convert_premium_rate": pd.to_numeric(info["TRANSFER_PREMIUM_RATIO"], errors="coerce"),
                "transfer_value": pd.to_numeric(info["TRANSFER_VALUE"], errors="coerce"),
                "transfer_price": pd.to_numeric(info["TRANSFER_PRICE"], errors="coerce"),
                "bond_name": info["SECURITY_SHORT_NAME"].astype(str),
                "listing_date": pd.to_datetime(info["LISTING_DATE"], errors="coerce"),
            }
        )

        spot_frame = pd.DataFrame(
            {
                "symbol": spot["code"].astype(str),
                "spot_symbol": spot["symbol"].astype(str),
                "cb_close": pd.to_numeric(spot["trade"], errors="coerce"),
                "amount": pd.to_numeric(spot["amount"], errors="coerce"),
                "bond_name_spot": spot["name"].astype(str),
            }
        )

        merged = info_frame.merge(spot_frame, on="symbol", how="left")
        merged["bond_name"] = merged["bond_name_spot"].fillna(merged["bond_name"])
        merged["cb_close"] = merged["cb_close"].fillna(pd.to_numeric(info["CURRENT_BOND_PRICE"], errors="coerce"))
        merged["amount"] = merged["amount"].fillna(0.0)
        merged["stock_momentum_5d"] = 0.0
        return merged[
            [
                "symbol",
                "spot_symbol",
                "bond_name",
                "stock_symbol",
                "cb_close",
                "convert_premium_rate",
                "transfer_value",
                "transfer_price",
                "amount",
                "stock_momentum_5d",
                "listing_date",
            ]
        ].dropna(subset=["symbol", "cb_close", "convert_premium_rate"])

    def _fetch_redeem_live(self) -> pd.DataFrame:
        redeem = ak.bond_cb_redeem_jsl()
        return pd.DataFrame(
            {
                "symbol": redeem["代码"].astype(str),
                "redeem_status": redeem["强赎状态"].astype(str),
                "redeem_count": redeem["强赎天计数"].astype(str),
                "remaining_size": pd.to_numeric(redeem["剩余规模"], errors="coerce"),
            }
        )

    def _is_snapshot_usable(self, universe: pd.DataFrame, redeem: pd.DataFrame) -> bool:
        if len(universe) < 20:
            return False
        merged = universe.merge(redeem, on="symbol", how="left")
        merged["redeem_status"] = merged["redeem_status"].fillna("正常")
        non_redeem = ~merged["redeem_status"].str.contains("强赎")
        return bool(non_redeem.any())

    def _fetch_bond_daily(self, symbol: str) -> pd.DataFrame:
        return ak.bond_zh_hs_cov_daily(symbol=self._normalize_symbol(symbol))

    def _normalize_symbol(self, symbol: str) -> str:
        if symbol.startswith(("sh", "sz", "bj")):
            return symbol
        if symbol.startswith(("110", "111", "113", "118")):
            return f"sh{symbol}"
        if symbol.startswith(("123", "127", "128")):
            return f"sz{symbol}"
        if symbol.startswith("81"):
            return f"bj{symbol}"
        return symbol

    def _fallback_universe(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "symbol": "123126",
                    "spot_symbol": "sz123126",
                    "bond_name": "瑞丰转债",
                    "stock_symbol": "300243",
                    "cb_close": 168.099,
                    "convert_premium_rate": 12.4,
                    "transfer_value": 149.55,
                    "transfer_price": 11.64,
                    "amount": 25_000_000,
                    "stock_momentum_5d": 0.04,
                    "listing_date": "2021-09-10",
                },
                {
                    "symbol": "118004",
                    "spot_symbol": "sh118004",
                    "bond_name": "博瑞转债",
                    "stock_symbol": "688166",
                    "cb_close": 183.044,
                    "convert_premium_rate": 15.2,
                    "transfer_value": 159.0,
                    "transfer_price": 34.74,
                    "amount": 19_000_000,
                    "stock_momentum_5d": 0.02,
                    "listing_date": "2022-01-04",
                },
                {
                    "symbol": "127024",
                    "spot_symbol": "sz127024",
                    "bond_name": "盈峰转债",
                    "stock_symbol": "000967",
                    "cb_close": 188.116,
                    "convert_premium_rate": 10.7,
                    "transfer_value": 169.6,
                    "transfer_price": 7.67,
                    "amount": 30_000_000,
                    "stock_momentum_5d": 0.01,
                    "listing_date": "2020-11-04",
                },
            ]
        )

    def _fallback_redeem(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {"symbol": "123126", "redeem_status": "已公告强赎", "redeem_count": "18/15 | 30", "remaining_size": 1.377},
                {"symbol": "118004", "redeem_status": "正常", "redeem_count": "6/15 | 30", "remaining_size": 1.002},
                {"symbol": "127024", "redeem_status": "正常", "redeem_count": "0/15 | 30", "remaining_size": 5.545},
            ]
        )

    def _fallback_history(self, symbol: str, rows: int) -> pd.DataFrame:
        index = pd.date_range(end=pd.Timestamp.today().normalize(), periods=rows, freq="B")
        base = 100.0 + (int(symbol[-2:]) % 10) * 2
        close = [base + step * 0.6 for step in range(rows)]
        return pd.DataFrame(
            {
                "date": index.strftime("%Y-%m-%d"),
                "open": close,
                "high": [value + 1 for value in close],
                "low": [value - 1 for value in close],
                "close": close,
                "volume": [1_000_000] * rows,
            }
        )

    def _fallback_stock_history(self, symbol: str, rows: int) -> pd.DataFrame:
        index = pd.date_range(end=pd.Timestamp.today().normalize(), periods=rows, freq="B")
        base = 10.0 + (int(symbol[-2:]) % 10)
        close = [base + step * 0.08 for step in range(rows)]
        return pd.DataFrame(
            {
                "date": index.strftime("%Y-%m-%d"),
                "close": close,
                "volume": [8_000_000] * rows,
            }
        )
