from __future__ import annotations

from pathlib import Path

import pandas as pd

from cb_qmt_ai.backtest.engine import run_backtest
from cb_qmt_ai.backtest.reports import write_equity_report
from cb_qmt_ai.broker.qmt_sim import QmtSimulationBroker
from cb_qmt_ai.config import Settings
from cb_qmt_ai.data.akshare_client import AKShareClient
from cb_qmt_ai.data.pipeline import build_candidate_bundle, build_rolling_signal_frame
from cb_qmt_ai.data.repository import DataRepository


def run_daily_workflow(base_dir: Path) -> dict:
    settings = Settings(base_dir=base_dir)
    settings.ensure_directories()

    repository = DataRepository(base_dir)
    client = AKShareClient()
    bundle = build_candidate_bundle(
        client=client,
        min_amount=settings.min_amount,
        top_n=settings.rebalance_count,
    )

    raw_snapshot_path = repository.write_csv("data/raw/universe_snapshot.csv", bundle.snapshot)
    rolling_universe = (
        bundle.candidates.sort_values("amount", ascending=False)
        .head(settings.max_universe_size)
        .reset_index(drop=True)
    )
    if rolling_universe.empty:
        rolling_universe = (
            bundle.snapshot[~bundle.snapshot["redeem_status"].fillna("").str.contains("强赎")]
            .sort_values("amount", ascending=False)
            .head(settings.max_universe_size)
            .reset_index(drop=True)
        )
    processed_candidates_path = repository.write_csv("data/processed/candidates.csv", rolling_universe)

    history_days = settings.backtest_years * 252 + settings.warmup_days + 1
    histories = client.fetch_histories(rolling_universe["symbol"].tolist(), history_days)
    stock_histories = client.fetch_stock_histories(
        rolling_universe["stock_symbol"].dropna().astype(str).tolist(),
        history_days,
    )
    signals, latest_selection = build_rolling_signal_frame(
        snapshot=rolling_universe,
        histories=histories,
        stock_histories=stock_histories,
        min_amount=settings.min_amount,
        top_n=settings.rebalance_count,
        warmup_days=settings.warmup_days,
    )
    if signals.empty:
        signals = pd.DataFrame(
            [{"date": pd.Timestamp.today().strftime("%Y-%m-%d"), "symbol": "CASH", "target_weight": 1.0, "next_return": 0.0, "price": 1.0}]
        )
        latest_selection = pd.DataFrame()

    backtest = run_backtest(signals, initial_cash=settings.initial_cash)
    signals_path = repository.write_csv("data/signals/latest_signals.csv", signals)
    selected_path = repository.write_csv("data/processed/selected.csv", latest_selection)
    report_path = write_equity_report(
        base_dir / "data" / "reports" / "equity_curve.csv",
        backtest.equity_curve,
    )

    broker = QmtSimulationBroker(initial_cash=settings.initial_cash)
    latest_prices = (
        signals.sort_values("date").groupby("symbol").tail(1).set_index("symbol")["price"].to_dict()
    )
    orders = []
    for row in latest_selection.itertuples(index=False):
        price = float(latest_prices.get(row.symbol, row.cb_close))
        target_weight = float(getattr(row, "target_weight", 1 / max(len(latest_selection), 1)))
        budget = settings.initial_cash * target_weight
        quantity = max(int(budget // max(price, 1.0)), 1)
        broker.place_order(symbol=row.symbol, quantity=quantity, price=price, side="BUY")
        orders.append({"symbol": row.symbol, "quantity": quantity, "price": price, "side": "BUY"})
    orders_path = repository.write_csv("data/signals/orders.csv", pd.DataFrame(orders))

    return {
        "status": "ok",
        "source": bundle.source,
        "raw_snapshot_path": str(raw_snapshot_path),
        "candidates_path": str(processed_candidates_path),
        "selected_path": str(selected_path),
        "signals_path": str(signals_path),
        "orders_path": str(orders_path),
        "report_path": str(report_path),
        "cash": broker.get_cash(),
        "selected_count": int(len(latest_selection)),
        "backtest_years": settings.backtest_years,
    }
