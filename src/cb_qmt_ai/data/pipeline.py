from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import pandas as pd

from cb_qmt_ai.data.akshare_client import AKShareClient, SnapshotResult
from cb_qmt_ai.strategy.factors import build_factor_frame
from cb_qmt_ai.strategy.filters import apply_basic_filters
from cb_qmt_ai.strategy.portfolio import select_portfolio, select_portfolio_for_strategy
from cb_qmt_ai.strategy.scoring import DEFAULT_FACTOR_WEIGHTS
from cb_qmt_ai.strategy.types import StrategyDefinition


@dataclass
class CandidateBundle:
    snapshot: pd.DataFrame
    candidates: pd.DataFrame
    selected: pd.DataFrame
    source: str


def prepare_candidates(merged: pd.DataFrame, min_amount: float, top_n: int) -> pd.DataFrame:
    filtered = apply_basic_filters(merged, min_amount=min_amount)
    factored = build_factor_frame(filtered)
    return select_portfolio(factored, top_n=top_n)


def _empty_strategy_frame(
    base_columns: list[str] | None = None,
    *,
    include_target_weight: bool,
) -> pd.DataFrame:
    columns = list(base_columns or [])
    if include_target_weight and "date" not in columns:
        columns.append("date")
    for column in ["score", "strategy_id", "strategy_name", "style_tag"]:
        if column not in columns:
            columns.append(column)
    if include_target_weight and "target_weight" not in columns:
        columns.append("target_weight")
    return pd.DataFrame({column: pd.Series(dtype="object") for column in columns})


def _build_rolling_strategy(min_amount: float, top_n: int) -> StrategyDefinition:
    return StrategyDefinition(
        strategy_id="legacy_rolling",
        name="Legacy Rolling",
        style_tag="balanced",
        portfolio_size=top_n,
        min_amount=min_amount,
        min_listing_age_days=60,
        exclude_redeem=True,
        factor_weights=dict(DEFAULT_FACTOR_WEIGHTS),
    )


def _build_feature_frame(
    snapshot: pd.DataFrame,
    histories: dict[str, pd.DataFrame],
    stock_histories: dict[str, pd.DataFrame] | None,
    warmup_days: int,
) -> pd.DataFrame:
    feature_rows: list[dict] = []

    for symbol, history in histories.items():
        if symbol not in snapshot["symbol"].astype(str).tolist():
            continue
        static_row = snapshot.loc[snapshot["symbol"].astype(str) == str(symbol)].iloc[0].to_dict()
        stock_symbol = str(static_row.get("stock_symbol", "")).zfill(6)
        enriched = history.copy()
        enriched["date"] = pd.to_datetime(enriched["date"], errors="coerce")
        enriched = enriched.sort_values("date").reset_index(drop=True)
        close = pd.to_numeric(enriched["close"], errors="coerce")
        volume = pd.to_numeric(enriched["volume"], errors="coerce")
        enriched["return_1d"] = close.pct_change()
        enriched["bond_momentum_5d"] = close / close.shift(5) - 1
        enriched["bond_momentum_10d"] = close / close.shift(10) - 1
        enriched["bond_momentum_20d"] = close / close.shift(20) - 1
        enriched["bond_momentum_60d"] = close / close.shift(60) - 1
        enriched["volatility_5d"] = enriched["return_1d"].rolling(5, min_periods=3).std()
        enriched["volatility_20d"] = enriched["return_1d"].rolling(20, min_periods=5).std()
        enriched["volatility_60d"] = enriched["return_1d"].rolling(60, min_periods=10).std()
        enriched["avg_volume_5d"] = volume.rolling(5, min_periods=3).mean()
        enriched["avg_volume_20d"] = volume.rolling(20, min_periods=5).mean()
        enriched["avg_volume_60d"] = volume.rolling(60, min_periods=10).mean()
        rolling_high_20 = close.rolling(20, min_periods=5).max()
        rolling_low_20 = close.rolling(20, min_periods=5).min()
        rolling_high_60 = close.rolling(60, min_periods=10).max()
        rolling_low_60 = close.rolling(60, min_periods=10).min()
        enriched["price_percentile_20d"] = ((close - rolling_low_20) / (rolling_high_20 - rolling_low_20)).clip(0, 1)
        enriched["price_percentile_60d"] = ((close - rolling_low_60) / (rolling_high_60 - rolling_low_60)).clip(0, 1)
        enriched["max_drawdown_20d"] = (close / rolling_high_20 - 1).fillna(0.0)
        enriched["max_drawdown_60d"] = (close / rolling_high_60 - 1).fillna(0.0)
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(14, min_periods=5).mean()
        loss = (-delta.clip(upper=0)).rolling(14, min_periods=5).mean()
        rs = gain.div(loss.mask(loss == 0))
        enriched["rsi_14"] = (100 - (100 / (1 + rs))).fillna(50.0)
        enriched["next_return"] = close.shift(-1).div(close) - 1

        stock_by_date: dict[str, dict] = {}
        if stock_histories and stock_symbol in stock_histories:
            stock_history = stock_histories[stock_symbol].copy()
            stock_history["date"] = pd.to_datetime(stock_history["date"], errors="coerce")
            stock_history = stock_history.sort_values("date").reset_index(drop=True)
            stock_close = pd.to_numeric(stock_history["close"], errors="coerce")
            stock_history["stock_momentum_5d"] = stock_close / stock_close.shift(5) - 1
            stock_history["stock_momentum_10d"] = stock_close / stock_close.shift(10) - 1
            stock_history["stock_momentum_20d"] = stock_close / stock_close.shift(20) - 1
            stock_history["stock_momentum_60d"] = stock_close / stock_close.shift(60) - 1
            stock_history["stock_volatility_20d"] = stock_close.pct_change().rolling(20, min_periods=5).std()
            stock_by_date = {
                row["date"].strftime("%Y-%m-%d"): row
                for row in stock_history[
                    [
                        "date",
                        "stock_momentum_5d",
                        "stock_momentum_10d",
                        "stock_momentum_20d",
                        "stock_momentum_60d",
                        "stock_volatility_20d",
                    ]
                ].to_dict("records")
            }

        for row in enriched.iloc[warmup_days:-1].itertuples(index=False):
            date_key = row.date.strftime("%Y-%m-%d")
            stock_row = stock_by_date.get(date_key, {})
            feature_rows.append(
                {
                    **static_row,
                    "symbol": str(symbol),
                    "date": date_key,
                    "cb_close": float(row.close),
                    "bond_momentum_5d": float(0.0 if pd.isna(row.bond_momentum_5d) else row.bond_momentum_5d),
                    "bond_momentum_10d": float(0.0 if pd.isna(row.bond_momentum_10d) else row.bond_momentum_10d),
                    "bond_momentum_20d": float(0.0 if pd.isna(row.bond_momentum_20d) else row.bond_momentum_20d),
                    "bond_momentum_60d": float(0.0 if pd.isna(row.bond_momentum_60d) else row.bond_momentum_60d),
                    "stock_momentum_5d": float(stock_row.get("stock_momentum_5d", 0.0) or 0.0),
                    "stock_momentum_10d": float(stock_row.get("stock_momentum_10d", 0.0) or 0.0),
                    "stock_momentum_20d": float(stock_row.get("stock_momentum_20d", 0.0) or 0.0),
                    "stock_momentum_60d": float(stock_row.get("stock_momentum_60d", 0.0) or 0.0),
                    "stock_volatility_20d": float(stock_row.get("stock_volatility_20d", 0.0) or 0.0),
                    "volatility_5d": float(0.0 if pd.isna(row.volatility_5d) else row.volatility_5d),
                    "volatility_20d": float(0.0 if pd.isna(row.volatility_20d) else row.volatility_20d),
                    "volatility_60d": float(0.0 if pd.isna(row.volatility_60d) else row.volatility_60d),
                    "avg_volume_5d": float(0.0 if pd.isna(row.avg_volume_5d) else row.avg_volume_5d),
                    "avg_volume_20d": float(0.0 if pd.isna(row.avg_volume_20d) else row.avg_volume_20d),
                    "avg_volume_60d": float(0.0 if pd.isna(row.avg_volume_60d) else row.avg_volume_60d),
                    "max_drawdown_20d": float(0.0 if pd.isna(row.max_drawdown_20d) else row.max_drawdown_20d),
                    "max_drawdown_60d": float(0.0 if pd.isna(row.max_drawdown_60d) else row.max_drawdown_60d),
                    "price_percentile_20d": float(0.5 if pd.isna(row.price_percentile_20d) else row.price_percentile_20d),
                    "price_percentile_60d": float(0.5 if pd.isna(row.price_percentile_60d) else row.price_percentile_60d),
                    "rsi_14": float(50.0 if pd.isna(row.rsi_14) else row.rsi_14),
                    "next_return": float(0.0 if pd.isna(row.next_return) else row.next_return),
                    "price": float(row.close),
                }
            )

    return pd.DataFrame(feature_rows)


def _build_daily_factor_frames(feature_frame: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    if feature_frame.empty:
        return []
    return [
        (str(current_date), build_factor_frame(day_frame).reset_index(drop=True))
        for current_date, day_frame in feature_frame.groupby("date")
    ]


def build_multi_strategy_signal_frames(
    snapshot: pd.DataFrame,
    histories: dict[str, pd.DataFrame],
    stock_histories: dict[str, pd.DataFrame] | None,
    strategies: Mapping[str, StrategyDefinition],
    warmup_days: int,
) -> dict[str, dict[str, pd.DataFrame]]:
    feature_frame = _build_feature_frame(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        warmup_days=warmup_days,
    )
    daily_factor_frames = _build_daily_factor_frames(feature_frame)
    base_columns = list(daily_factor_frames[0][1].columns) if daily_factor_frames else None
    outputs: dict[str, dict[str, pd.DataFrame]] = {}

    for strategy_id, strategy in strategies.items():
        if strategy_id != strategy.strategy_id:
            raise ValueError(
                f"Strategy mapping key '{strategy_id}' does not match strategy_id '{strategy.strategy_id}'"
            )
        signal_frames: list[pd.DataFrame] = []
        latest_selection = _empty_strategy_frame(base_columns, include_target_weight=False)
        for current_date, day_frame in daily_factor_frames:
            prepared = select_portfolio_for_strategy(day_frame, strategy).copy()
            if prepared.empty:
                continue
            prepared["target_weight"] = 1 / len(prepared)
            prepared["date"] = current_date
            signal_frames.append(prepared)
            latest_selection = prepared
        signals = (
            pd.concat(signal_frames, ignore_index=True)
            if signal_frames
            else _empty_strategy_frame(base_columns, include_target_weight=True)
        )
        outputs[strategy_id] = {
            "signals": signals,
            "latest_selection": latest_selection.reset_index(drop=True),
        }

    return outputs


def build_rolling_signal_frame(
    snapshot: pd.DataFrame,
    histories: dict[str, pd.DataFrame],
    stock_histories: dict[str, pd.DataFrame] | None,
    min_amount: float,
    top_n: int,
    warmup_days: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    strategy = _build_rolling_strategy(min_amount=min_amount, top_n=top_n)
    outputs = build_multi_strategy_signal_frames(
        snapshot=snapshot,
        histories=histories,
        stock_histories=stock_histories,
        strategies={strategy.strategy_id: strategy},
        warmup_days=warmup_days,
    )
    result = outputs[strategy.strategy_id]
    signals = result["signals"].drop(columns=["strategy_id", "strategy_name", "style_tag"], errors="ignore")
    latest_selection = result["latest_selection"].drop(
        columns=["strategy_id", "strategy_name", "style_tag"],
        errors="ignore",
    )
    if signals.empty:
        signals = pd.DataFrame()
    if latest_selection.empty:
        latest_selection = pd.DataFrame()
    return signals.reset_index(drop=True), latest_selection.reset_index(drop=True)


def build_candidate_bundle(client: AKShareClient, min_amount: float, top_n: int) -> CandidateBundle:
    snapshot_result: SnapshotResult = client.fetch_snapshot()
    snapshot = snapshot_result.universe.merge(snapshot_result.redeem, on="symbol", how="left")
    snapshot["redeem_status"] = snapshot["redeem_status"].fillna("正常")
    snapshot["redeem_count"] = snapshot["redeem_count"].fillna("")
    snapshot["remaining_size"] = pd.to_numeric(snapshot["remaining_size"], errors="coerce").fillna(0.0)
    candidates = apply_basic_filters(snapshot, min_amount=min_amount)
    candidates = build_factor_frame(candidates)
    selected = select_portfolio(candidates, top_n=top_n)
    return CandidateBundle(
        snapshot=snapshot.reset_index(drop=True),
        candidates=candidates.reset_index(drop=True),
        selected=selected.reset_index(drop=True),
        source=snapshot_result.source,
    )
