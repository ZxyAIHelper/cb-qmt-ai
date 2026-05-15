from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Iterable

import akshare as ak
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class SnapshotResult:
    universe: pd.DataFrame
    redeem: pd.DataFrame
    source: str
    diagnostics: dict


def _format_exception(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}"


class AKShareClient:
    def __init__(self) -> None:
        self.diagnostics: dict[str, dict] = {}
        self._reset_diagnostics()

    def fetch_snapshot(self) -> SnapshotResult:
        self.diagnostics["snapshot"] = {"components": {}}
        universe, universe_meta = self._fetch_with_fallback(
            key="snapshot.universe",
            live_fetch=self._fetch_universe_live,
            fallback_fetch=self._fallback_universe,
        )
        redeem, redeem_meta = self._fetch_with_fallback(
            key="snapshot.redeem",
            live_fetch=self._fetch_redeem_live,
            fallback_fetch=self._fallback_redeem,
        )
        self.diagnostics["snapshot"]["universe"] = universe_meta
        self.diagnostics["snapshot"]["redeem"] = redeem_meta
        source = self._combine_source_labels(universe_meta["source"], redeem_meta["source"])
        return SnapshotResult(universe=universe, redeem=redeem, source=source, diagnostics=self.diagnostics)

    def fetch_histories(self, symbols: Iterable[str], lookback_days: int) -> dict[str, pd.DataFrame]:
        self.diagnostics["bond_histories"] = {}
        histories: dict[str, pd.DataFrame] = {}
        for symbol in symbols:
            try:
                history = self._call_with_retries(lambda: self._fetch_bond_daily(symbol)).tail(lookback_days + 1).copy()
                self.diagnostics["bond_histories"][str(symbol)] = {
                    "source": "live",
                    "rows": int(len(history)),
                    "error": None,
                }
            except Exception as exc:
                history = self._fallback_history(symbol, lookback_days + 1)
                error = _format_exception(exc)
                self.diagnostics["bond_histories"][str(symbol)] = {
                    "source": "fallback",
                    "rows": int(len(history)),
                    "error": error,
                }
                logger.warning("AKShare bond history fallback for %s: %s", symbol, error)
            history["symbol"] = symbol
            histories[symbol] = history
        return histories

    def fetch_stock_histories(self, symbols: Iterable[str], lookback_days: int) -> dict[str, pd.DataFrame]:
        self.diagnostics["stock_histories"] = {}
        histories: dict[str, pd.DataFrame] = {}
        end_date = pd.Timestamp.today().strftime("%Y%m%d")
        start_date = (pd.Timestamp.today() - pd.tseries.offsets.BDay(lookback_days + 30)).strftime("%Y%m%d")
        for symbol in symbols:
            symbol = str(symbol).zfill(6)
            try:
                history = self._call_with_retries(
                    lambda: self._fetch_stock_daily(symbol=symbol, start_date=start_date, end_date=end_date)
                ).tail(lookback_days + 1).copy()
                self.diagnostics["stock_histories"][symbol] = {
                    "source": "live",
                    "rows": int(len(history)),
                    "error": None,
                }
            except Exception as exc:
                history = self._fallback_stock_history(symbol, lookback_days + 1)
                error = _format_exception(exc)
                self.diagnostics["stock_histories"][symbol] = {
                    "source": "fallback",
                    "rows": int(len(history)),
                    "error": error,
                }
                logger.warning("AKShare stock history fallback for %s: %s", symbol, error)
            histories[symbol] = history
        return histories

    def _fetch_universe_live(self) -> pd.DataFrame:
        errors: list[str] = []
        for fetcher in (self._fetch_universe_from_cov, self._fetch_universe_from_jsl):
            try:
                frame = fetcher()
                if len(frame) < 20:
                    raise ValueError(f"returned only {len(frame)} rows")
                return frame
            except Exception as exc:
                errors.append(f"{fetcher.__name__}: {_format_exception(exc)}")
        raise RuntimeError("; ".join(errors))

    def _fetch_universe_from_cov(self) -> pd.DataFrame:
        cov = self._load_component("snapshot", "bond_zh_cov", ak.bond_zh_cov)
        spot = self._load_component("snapshot", "bond_zh_hs_cov_spot", ak.bond_zh_hs_cov_spot)

        cov_frame = pd.DataFrame(
            {
                "symbol": cov["债券代码"].astype(str),
                "stock_symbol": cov["正股代码"].astype(str).str.zfill(6),
                "convert_premium_rate": pd.to_numeric(cov["转股溢价率"], errors="coerce"),
                "transfer_value": pd.to_numeric(cov["转股价值"], errors="coerce"),
                "transfer_price": pd.to_numeric(cov["转股价"], errors="coerce"),
                "bond_name": cov["债券简称"].astype(str),
                "cb_close": pd.to_numeric(cov["债现价"], errors="coerce"),
                "listing_date": pd.to_datetime(cov["上市时间"], errors="coerce"),
            }
        )

        spot_frame = pd.DataFrame(
            {
                "symbol": spot["code"].astype(str),
                "spot_symbol": spot["symbol"].astype(str),
                "spot_cb_close": pd.to_numeric(spot["trade"], errors="coerce"),
                "amount": pd.to_numeric(spot["amount"], errors="coerce"),
                "bond_name_spot": spot["name"].astype(str),
            }
        )

        merged = cov_frame.merge(spot_frame, on="symbol", how="left")
        merged["bond_name"] = merged["bond_name_spot"].fillna(merged["bond_name"])
        merged["cb_close"] = merged["spot_cb_close"].fillna(merged["cb_close"])
        merged["spot_symbol"] = merged["spot_symbol"].fillna(merged["symbol"].map(self._normalize_symbol))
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
        ].dropna(subset=["symbol", "stock_symbol", "cb_close", "convert_premium_rate", "transfer_value", "transfer_price"])

    def _fetch_universe_from_jsl(self) -> pd.DataFrame:
        current = self._load_component("snapshot", "bond_cb_jsl", ak.bond_cb_jsl)
        listing = self._load_component("snapshot", "bond_zh_cov_info_ths", ak.bond_zh_cov_info_ths)
        try:
            spot = ak.bond_zh_hs_cov_spot()
            self._record_component("snapshot", "bond_zh_hs_cov_spot", "live", len(spot), None)
        except Exception as exc:
            spot = pd.DataFrame(columns=["code", "symbol", "amount", "name"])
            self._record_component("snapshot", "bond_zh_hs_cov_spot", "fallback", 0, _format_exception(exc))
            logger.warning("AKShare component fallback for %s: %s", "bond_zh_hs_cov_spot", _format_exception(exc))

        current_frame = pd.DataFrame(
            {
                "symbol": current["代码"].astype(str),
                "bond_name": current["转债名称"].astype(str),
                "stock_symbol": current["正股代码"].astype(str).str.zfill(6),
                "cb_close": pd.to_numeric(current["现价"], errors="coerce"),
                "convert_premium_rate": pd.to_numeric(current["转股溢价率"], errors="coerce"),
                "transfer_value": pd.to_numeric(current["转股价值"], errors="coerce"),
                "transfer_price": pd.to_numeric(current["转股价"], errors="coerce"),
                "amount": pd.to_numeric(current["成交额"], errors="coerce") * 10_000,
            }
        )
        listing_frame = pd.DataFrame(
            {
                "symbol": listing["债券代码"].astype(str),
                "listing_date": pd.to_datetime(listing["上市日期"], errors="coerce"),
            }
        )
        spot_frame = pd.DataFrame(
            {
                "symbol": spot["code"].astype(str),
                "spot_symbol": spot["symbol"].astype(str),
            }
        )
        merged = current_frame.merge(listing_frame, on="symbol", how="left").merge(spot_frame, on="symbol", how="left")
        merged["spot_symbol"] = merged["spot_symbol"].fillna(merged["symbol"].map(self._normalize_symbol))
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
        ].dropna(subset=["symbol", "stock_symbol", "cb_close", "convert_premium_rate", "transfer_value", "transfer_price"])

    def _fetch_redeem_live(self) -> pd.DataFrame:
        redeem = self._load_component("snapshot", "bond_cb_redeem_jsl", ak.bond_cb_redeem_jsl)
        return pd.DataFrame(
            {
                "symbol": redeem["代码"].astype(str),
                "redeem_status": redeem["强赎状态"].astype(str),
                "redeem_count": redeem["强赎天计数"].astype(str),
                "remaining_size": pd.to_numeric(redeem["剩余规模"], errors="coerce"),
            }
        )

    def _fetch_bond_daily(self, symbol: str) -> pd.DataFrame:
        return ak.bond_zh_hs_cov_daily(symbol=self._normalize_symbol(symbol))

    def _fetch_stock_daily(self, symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
        history = ak.stock_zh_a_daily(
            symbol=self._normalize_stock_symbol(symbol),
            start_date=start_date,
            end_date=end_date,
            adjust="qfq",
        ).copy()
        date_column = "date" if "date" in history.columns else "日期"
        close_column = "close" if "close" in history.columns else "收盘"
        volume_column = "volume" if "volume" in history.columns else "成交量"
        return pd.DataFrame(
            {
                "date": pd.to_datetime(history[date_column], errors="coerce").dt.strftime("%Y-%m-%d"),
                "close": pd.to_numeric(history[close_column], errors="coerce"),
                "volume": pd.to_numeric(history[volume_column], errors="coerce"),
            }
        )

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

    def _normalize_stock_symbol(self, symbol: str) -> str:
        if symbol.startswith(("sh", "sz", "bj")):
            return symbol
        if symbol.startswith(("600", "601", "603", "605", "688", "689")):
            return f"sh{symbol}"
        if symbol.startswith(("000", "001", "002", "003", "300", "301")):
            return f"sz{symbol}"
        if symbol.startswith(("430", "830", "831", "832", "833", "834", "835", "836", "837", "838", "839", "870", "871", "872", "873", "874", "875", "876", "877", "878", "879", "880", "881", "882", "883", "884", "885", "886", "887", "888", "889")):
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

    def _reset_diagnostics(self) -> None:
        self.diagnostics = {
            "snapshot": {"components": {}},
            "bond_histories": {},
            "stock_histories": {},
        }

    def _fetch_with_fallback(self, key: str, live_fetch, fallback_fetch) -> tuple[pd.DataFrame, dict]:
        try:
            frame = live_fetch()
            return frame, {"source": "live", "rows": int(len(frame)), "error": None}
        except Exception as exc:
            error = _format_exception(exc)
            logger.warning("AKShare fallback for %s: %s", key, error)
            frame = fallback_fetch()
            return frame, {"source": "fallback", "rows": int(len(frame)), "error": error}

    def _combine_source_labels(self, universe_source: str, redeem_source: str) -> str:
        if universe_source == "live" and redeem_source == "live":
            return "live"
        if universe_source == "fallback" and redeem_source == "fallback":
            return "fallback"
        return "partial_fallback"

    def _load_component(self, scope: str, name: str, loader) -> pd.DataFrame:
        try:
            frame = loader()
            self._record_component(scope, name, "live", len(frame), None)
            return frame
        except Exception as exc:
            error = _format_exception(exc)
            self._record_component(scope, name, "fallback", 0, error)
            logger.warning("AKShare component failure for %s: %s", name, error)
            raise

    def _record_component(self, scope: str, name: str, source: str, rows: int, error: str | None) -> None:
        bucket = self.diagnostics.setdefault(scope, {}).setdefault("components", {})
        bucket[name] = {"source": source, "rows": int(rows), "error": error}

    def _call_with_retries(self, loader, attempts: int = 2):
        last_error: Exception | None = None
        for _ in range(attempts):
            try:
                return loader()
            except Exception as exc:
                last_error = exc
        if last_error is None:
            raise RuntimeError("loader failed without raising an exception")
        raise last_error
