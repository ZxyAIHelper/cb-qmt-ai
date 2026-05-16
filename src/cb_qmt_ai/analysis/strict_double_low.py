from __future__ import annotations

from dataclasses import dataclass

import akshare as ak
import pandas as pd
from tqdm import tqdm

from cb_qmt_ai.backtest.engine import run_backtest


RATING_ORDER = {
    "AAA": 7,
    "AA+": 6,
    "AA": 5,
    "AA-": 4,
    "A+": 3,
    "A": 2,
    "A-": 1,
}


@dataclass
class StrictDoubleLowResult:
    snapshot: pd.DataFrame
    signals: pd.DataFrame
    equity_curve: pd.DataFrame
    latest_selection: pd.DataFrame
    summary: dict[str, float | str]


def normalize_jsl_snapshot(raw: pd.DataFrame, min_credit_rating: str = "A-") -> pd.DataFrame:
    def _series(name: str, default: object = "") -> pd.Series:
        if name in raw.columns:
            return raw[name]
        return pd.Series([default] * len(raw), index=raw.index)

    frame = pd.DataFrame(
        {
            "symbol": _series("代码").astype(str),
            "bond_name": _series("转债名称").astype(str),
            "stock_symbol": _series("正股代码").astype(str).str.zfill(6),
            "cb_close": pd.to_numeric(_series("现价"), errors="coerce"),
            "convert_premium_rate": pd.to_numeric(_series("转股溢价率"), errors="coerce"),
            "transfer_value": pd.to_numeric(_series("转股价值"), errors="coerce"),
            "transfer_price": pd.to_numeric(_series("转股价"), errors="coerce"),
            "amount": pd.to_numeric(_series("成交额", 0.0), errors="coerce") * 10_000,
            "credit_rating": _series("债券评级").astype(str),
            "maturity_date": pd.to_datetime(_series("到期时间"), errors="coerce").dt.strftime("%Y-%m-%d"),
            "remaining_years": pd.to_numeric(_series("剩余年限"), errors="coerce"),
            "double_low": pd.to_numeric(_series("双低"), errors="coerce"),
            "redeem_status": _series("redeem_status", "正常").astype(str),
        }
    )
    result = frame.copy()
    result = result[result["credit_rating"].map(_rating_score).fillna(0) >= _rating_score(min_credit_rating)]
    result = result[~result["redeem_status"].fillna("").str.contains("强赎")]
    result = result.dropna(subset=["symbol", "cb_close", "convert_premium_rate", "double_low"])
    return result.reset_index(drop=True)


def build_strict_double_low_signals(
    snapshot: pd.DataFrame,
    histories: dict[str, pd.DataFrame],
    start_date: str,
    portfolio_size: int = 10,
    min_credit_rating: str = "A-",
) -> pd.DataFrame:
    daily_rows: list[pd.DataFrame] = []
    if "symbol" in snapshot.columns:
        allowed = snapshot.copy()
        allowed["symbol"] = allowed["symbol"].astype(str)
        if "credit_rating" not in allowed.columns:
            allowed["credit_rating"] = ""
        if "redeem_status" not in allowed.columns:
            allowed["redeem_status"] = "正常"
        allowed["credit_rating"] = allowed["credit_rating"].astype(str)
        allowed["redeem_status"] = allowed["redeem_status"].astype(str)
        allowed = allowed[allowed["credit_rating"].map(_rating_score).fillna(0) >= _rating_score(min_credit_rating)]
        allowed = allowed[~allowed["redeem_status"].fillna("").str.contains("强赎")]
        allowed = allowed.reset_index(drop=True)
    else:
        allowed = normalize_jsl_snapshot(snapshot, min_credit_rating=min_credit_rating)
    allowed_symbols = set(allowed["symbol"].astype(str))
    static_fields = {
        row["symbol"]: row
        for row in allowed.to_dict("records")
    }
    per_symbol_rows: list[pd.DataFrame] = []
    for symbol, history in histories.items():
        if str(symbol) not in allowed_symbols:
            continue
        if history.empty:
            continue
        rows = history.copy()
        rows["symbol"] = str(symbol)
        rows["date"] = pd.to_datetime(rows["date"], errors="coerce")
        rows = rows.sort_values("date").reset_index(drop=True)
        rows = rows[rows["date"] >= pd.Timestamp(start_date)].reset_index(drop=True)
        if rows.empty:
            continue
        rows["next_return"] = pd.to_numeric(rows["next_return"], errors="coerce").fillna(0.0)
        static = static_fields[str(symbol)]
        for column in ["bond_name", "stock_symbol", "credit_rating", "maturity_date", "remaining_years", "redeem_status"]:
            rows[column] = static.get(column)
        per_symbol_rows.append(rows)
    if not per_symbol_rows:
        return pd.DataFrame()
    full = pd.concat(per_symbol_rows, ignore_index=True)
    for current_date, day_frame in full.groupby("date"):
        selected = day_frame.sort_values(["double_low", "symbol"], ascending=[True, True]).head(portfolio_size).copy()
        if selected.empty:
            continue
        selected["target_weight"] = 1 / len(selected)
        selected["date"] = pd.Timestamp(current_date).strftime("%Y-%m-%d")
        daily_rows.append(selected)
    if not daily_rows:
        return pd.DataFrame()
    return pd.concat(daily_rows, ignore_index=True)


def summarize_window_metrics(equity_curve: pd.DataFrame, initial_cash: float) -> dict[str, float | str]:
    if equity_curve.empty:
        return {
            "last_date": "",
            "ytd_return": 0.0,
            "previous_return": 0.0,
            "today_return": 0.0,
            "high_return": 0.0,
            "low_return": 0.0,
        }
    frame = equity_curve.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame = frame.sort_values("date").reset_index(drop=True)
    cum = frame["equity"].astype(float) / float(initial_cash) - 1
    return {
        "last_date": frame.iloc[-1]["date"].strftime("%Y-%m-%d"),
        "ytd_return": round(float(cum.iloc[-1]), 12),
        "previous_return": round(float(cum.iloc[-2]) if len(cum) >= 2 else float(cum.iloc[-1]), 12),
        "today_return": round(float(frame.iloc[-1]["portfolio_return"]), 12),
        "high_return": round(float(cum.max()), 12),
        "low_return": round(float(cum.min()), 12),
    }


def _rating_score(rating: str) -> int:
    return RATING_ORDER.get(str(rating).strip().upper(), 0)


def fetch_online_snapshot(min_credit_rating: str = "A-") -> pd.DataFrame:
    current = ak.bond_cb_jsl()
    redeem = ak.bond_cb_redeem_jsl()
    redeem_frame = pd.DataFrame(
        {
            "代码": redeem["代码"].astype(str),
            "redeem_status": redeem["强赎状态"].astype(str),
        }
    )
    merged = current.merge(redeem_frame, on="代码", how="left")
    merged["redeem_status"] = merged["redeem_status"].fillna("正常")
    return normalize_jsl_snapshot(merged, min_credit_rating=min_credit_rating)


def enrich_snapshot_with_profiles(snapshot: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for row in tqdm(snapshot.to_dict("records"), leave=False):
        symbol = str(row["symbol"])
        market_symbol = f"sh{symbol}" if symbol.startswith(("110", "111", "113", "118")) else f"sz{symbol}"
        try:
            profile = ak.bond_cb_profile_sina(symbol=market_symbol)
            items = dict(zip(profile["item"], profile["value"]))
        except Exception:
            items = {}
        rows.append(
            {
                **row,
                "credit_rating": str(items.get("信用等级", "")),
                "maturity_date": str(items.get("到期日", "")),
            }
        )
    result = pd.DataFrame(rows)
    if "redeem_status" not in result.columns:
        result["redeem_status"] = "正常"
    result["redeem_status"] = result["redeem_status"].fillna("正常")
    result["credit_rating"] = result["credit_rating"].fillna("")
    result["maturity_date"] = pd.to_datetime(result["maturity_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return result


def fetch_value_analysis_histories(symbols: list[str], start_date: str) -> dict[str, pd.DataFrame]:
    histories: dict[str, pd.DataFrame] = {}
    start_ts = pd.Timestamp(start_date)
    for symbol in tqdm(symbols, leave=False):
        try:
            frame = ak.bond_zh_cov_value_analysis(symbol=str(symbol)).copy()
        except Exception:
            continue
        frame["date"] = pd.to_datetime(frame["日期"], errors="coerce")
        frame["cb_close"] = pd.to_numeric(frame["收盘价"], errors="coerce")
        frame["transfer_value"] = pd.to_numeric(frame["转股价值"], errors="coerce")
        frame["convert_premium_rate"] = pd.to_numeric(frame["转股溢价率"], errors="coerce")
        frame["pure_bond_value"] = pd.to_numeric(frame["纯债价值"], errors="coerce")
        frame["pure_bond_premium_rate"] = pd.to_numeric(frame["纯债溢价率"], errors="coerce")
        derived_close = frame["transfer_value"] * (1 + frame["convert_premium_rate"] / 100.0)
        frame["cb_close"] = frame["cb_close"].fillna(derived_close)
        frame["double_low"] = frame["cb_close"] + frame["convert_premium_rate"]
        frame = frame.dropna(subset=["date", "cb_close", "convert_premium_rate", "double_low"])
        frame = frame[frame["date"] >= start_ts].sort_values("date").reset_index(drop=True)
        if frame.empty:
            continue
        frame["next_return"] = frame["cb_close"].shift(-1).div(frame["cb_close"]) - 1
        histories[str(symbol)] = frame[
            [
                "date",
                "cb_close",
                "transfer_value",
                "convert_premium_rate",
                "pure_bond_value",
                "pure_bond_premium_rate",
                "double_low",
                "next_return",
            ]
        ].assign(date=lambda x: x["date"].dt.strftime("%Y-%m-%d"))
    return histories


def run_online_strict_double_low(
    *,
    start_date: str,
    initial_cash: float = 100000.0,
    portfolio_size: int = 10,
    min_credit_rating: str = "A-",
) -> StrictDoubleLowResult:
    snapshot = fetch_online_snapshot(min_credit_rating=min_credit_rating)
    histories = fetch_value_analysis_histories(snapshot["symbol"].astype(str).tolist(), start_date=start_date)
    signals = build_strict_double_low_signals(
        snapshot=snapshot,
        histories=histories,
        start_date=start_date,
        portfolio_size=portfolio_size,
        min_credit_rating=min_credit_rating,
    )
    backtest = run_backtest(signals, initial_cash=initial_cash)
    latest_date = str(signals["date"].max()) if not signals.empty else ""
    latest_selection = signals.loc[signals["date"] == latest_date].reset_index(drop=True) if latest_date else pd.DataFrame()
    summary = summarize_window_metrics(backtest.equity_curve, initial_cash=initial_cash)
    return StrictDoubleLowResult(
        snapshot=snapshot,
        signals=signals,
        equity_curve=backtest.equity_curve,
        latest_selection=latest_selection,
        summary=summary,
    )


def run_strict_double_low_from_snapshot(
    snapshot: pd.DataFrame,
    *,
    start_date: str,
    initial_cash: float = 100000.0,
    portfolio_size: int = 10,
    min_credit_rating: str = "A-",
) -> StrictDoubleLowResult:
    normalized = snapshot.copy()
    normalized["symbol"] = normalized["symbol"].astype(str)
    if "credit_rating" not in normalized.columns:
        normalized["credit_rating"] = ""
    if "redeem_status" not in normalized.columns:
        normalized["redeem_status"] = "正常"
    if "maturity_date" not in normalized.columns:
        normalized["maturity_date"] = pd.Series([pd.NA] * len(normalized), index=normalized.index)
    normalized["credit_rating"] = normalized["credit_rating"].fillna("").astype(str)
    normalized["redeem_status"] = normalized["redeem_status"].fillna("正常").astype(str)
    normalized["maturity_date"] = pd.to_datetime(normalized["maturity_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    normalized = normalized[
        normalized["credit_rating"].map(_rating_score).fillna(0) >= _rating_score(min_credit_rating)
    ]
    normalized = normalized[~normalized["redeem_status"].fillna("").str.contains("强赎")]
    normalized = normalized[
        normalized["maturity_date"].isna()
        | (pd.to_datetime(normalized["maturity_date"], errors="coerce") > pd.Timestamp(start_date))
    ].reset_index(drop=True)
    histories = fetch_value_analysis_histories(normalized["symbol"].astype(str).tolist(), start_date=start_date)
    signals = build_strict_double_low_signals(
        snapshot=normalized,
        histories=histories,
        start_date=start_date,
        portfolio_size=portfolio_size,
        min_credit_rating=min_credit_rating,
    )
    backtest = run_backtest(signals, initial_cash=initial_cash)
    latest_date = str(signals["date"].max()) if not signals.empty else ""
    latest_selection = signals.loc[signals["date"] == latest_date].reset_index(drop=True) if latest_date else pd.DataFrame()
    summary = summarize_window_metrics(backtest.equity_curve, initial_cash=initial_cash)
    return StrictDoubleLowResult(
        snapshot=normalized,
        signals=signals,
        equity_curve=backtest.equity_curve,
        latest_selection=latest_selection,
        summary=summary,
    )
