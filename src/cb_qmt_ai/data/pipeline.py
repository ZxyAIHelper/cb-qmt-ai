from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from cb_qmt_ai.data.akshare_client import AKShareClient, SnapshotResult
from cb_qmt_ai.strategy.factors import build_factor_frame
from cb_qmt_ai.strategy.filters import apply_basic_filters
from cb_qmt_ai.strategy.portfolio import select_portfolio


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


def build_rolling_signal_frame(
    snapshot: pd.DataFrame,
    histories: dict[str, pd.DataFrame],
    min_amount: float,
    top_n: int,
    warmup_days: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    feature_rows: list[dict] = []

    for symbol, history in histories.items():
        if symbol not in snapshot["symbol"].astype(str).tolist():
            continue
        static_row = snapshot.loc[snapshot["symbol"].astype(str) == str(symbol)].iloc[0].to_dict()
        enriched = history.copy()
        enriched["date"] = pd.to_datetime(enriched["date"], errors="coerce")
        enriched = enriched.sort_values("date").reset_index(drop=True)
        enriched["return_1d"] = pd.to_numeric(enriched["close"], errors="coerce").pct_change()
        enriched["bond_momentum_5d"] = enriched["close"] / enriched["close"].shift(5) - 1
        enriched["bond_momentum_20d"] = enriched["close"] / enriched["close"].shift(20) - 1
        enriched["volatility_20d"] = enriched["return_1d"].rolling(20, min_periods=5).std()
        enriched["avg_volume_20d"] = (
            pd.to_numeric(enriched["volume"], errors="coerce").rolling(20, min_periods=5).mean()
        )
        enriched["next_return"] = enriched["close"].shift(-1) / enriched["close"] - 1

        for row in enriched.iloc[warmup_days:-1].itertuples(index=False):
            feature_rows.append(
                {
                    **static_row,
                    "symbol": str(symbol),
                    "date": row.date.strftime("%Y-%m-%d"),
                    "cb_close": float(row.close),
                    "bond_momentum_5d": float(0.0 if pd.isna(row.bond_momentum_5d) else row.bond_momentum_5d),
                    "bond_momentum_20d": float(0.0 if pd.isna(row.bond_momentum_20d) else row.bond_momentum_20d),
                    "volatility_20d": float(0.0 if pd.isna(row.volatility_20d) else row.volatility_20d),
                    "avg_volume_20d": float(0.0 if pd.isna(row.avg_volume_20d) else row.avg_volume_20d),
                    "next_return": float(0.0 if pd.isna(row.next_return) else row.next_return),
                    "price": float(row.close),
                }
            )

    feature_frame = pd.DataFrame(feature_rows)
    if feature_frame.empty:
        return pd.DataFrame(), pd.DataFrame()

    signal_frames: list[pd.DataFrame] = []
    latest_selection = pd.DataFrame()
    for current_date, day_frame in feature_frame.groupby("date"):
        prepared = prepare_candidates(day_frame, min_amount=min_amount, top_n=top_n).copy()
        if prepared.empty:
            continue
        prepared["target_weight"] = 1 / len(prepared)
        prepared["date"] = current_date
        signal_frames.append(prepared)
        latest_selection = prepared

    signals = pd.concat(signal_frames, ignore_index=True) if signal_frames else pd.DataFrame()
    return signals, latest_selection.reset_index(drop=True)


def build_candidate_bundle(client: AKShareClient, min_amount: float, top_n: int) -> CandidateBundle:
    snapshot_result: SnapshotResult = client.fetch_snapshot()
    snapshot = snapshot_result.universe.merge(snapshot_result.redeem, on="symbol", how="left")
    snapshot["redeem_status"] = snapshot["redeem_status"].fillna("正常")
    snapshot["redeem_count"] = snapshot["redeem_count"].fillna("")
    candidates = apply_basic_filters(snapshot, min_amount=min_amount)
    candidates = build_factor_frame(candidates)
    selected = select_portfolio(candidates, top_n=top_n)
    return CandidateBundle(
        snapshot=snapshot.reset_index(drop=True),
        candidates=candidates.reset_index(drop=True),
        selected=selected.reset_index(drop=True),
        source=snapshot_result.source,
    )
