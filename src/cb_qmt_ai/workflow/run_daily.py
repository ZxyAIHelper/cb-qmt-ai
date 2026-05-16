from __future__ import annotations

from pathlib import Path
from datetime import datetime

import pandas as pd

from cb_qmt_ai.backtest.engine import run_backtest
from cb_qmt_ai.backtest.metrics import summarize_equity_curve
from cb_qmt_ai.backtest.reports import write_equity_report
from cb_qmt_ai.config import Settings
from cb_qmt_ai.data.akshare_client import AKShareClient
from cb_qmt_ai.data.history_cache import sync_bond_histories, sync_stock_histories
from cb_qmt_ai.data.pipeline import build_candidate_bundle, build_multi_strategy_signal_frames
from cb_qmt_ai.data.repository import DataRepository
from cb_qmt_ai.data.sqlite_store import SQLiteStore
from cb_qmt_ai.reporting import generate_report_page
from cb_qmt_ai.sim.account_engine import run_sim_account_day
from cb_qmt_ai.sim.health import build_strategy_health_frame
from cb_qmt_ai.strategy.library import build_default_strategy_library
from cb_qmt_ai.strategy.recommender import build_strategy_recommendations

SIM_ACCOUNT_ID = "default_sim"


def _build_cash_signals(strategy_id: str, strategy_name: str, style_tag: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "date": pd.Timestamp.today().strftime("%Y-%m-%d"),
                "symbol": "CASH",
                "target_weight": 1.0,
                "next_return": 0.0,
                "price": 1.0,
                "strategy_id": strategy_id,
                "strategy_name": strategy_name,
                "style_tag": style_tag,
            }
        ]
    )


def _recent_window_return(equity_curve: pd.DataFrame, window: int) -> float:
    if equity_curve.empty or "equity" not in equity_curve.columns:
        return 0.0
    equity = equity_curve["equity"].astype(float)
    if equity.empty:
        return 0.0
    if len(equity) == 1:
        return 0.0
    start_index = max(len(equity) - window - 1, 0)
    start = float(equity.iloc[start_index])
    end = float(equity.iloc[-1])
    return (end - start) / start if start else 0.0


def _prepare_snapshot_for_store(snapshot: pd.DataFrame, source: str) -> pd.DataFrame:
    if snapshot.empty:
        return pd.DataFrame(
            columns=[
                "snapshot_date",
                "bond_symbol",
                "spot_symbol",
                "bond_name",
                "stock_symbol",
                "cb_close",
                "convert_premium_rate",
                "transfer_value",
                "transfer_price",
                "amount",
                "redeem_status",
                "redeem_count",
                "remaining_size",
                "listing_date",
                "source",
                "updated_at",
            ]
        )
    run_date = pd.Timestamp.today().strftime("%Y-%m-%d")
    updated_at = datetime.now().isoformat(timespec="seconds")
    return pd.DataFrame(
        {
            "snapshot_date": run_date,
            "bond_symbol": snapshot["symbol"].astype(str),
            "spot_symbol": snapshot.get("spot_symbol"),
            "bond_name": snapshot.get("bond_name"),
            "stock_symbol": snapshot.get("stock_symbol"),
            "cb_close": pd.to_numeric(snapshot.get("cb_close"), errors="coerce"),
            "convert_premium_rate": pd.to_numeric(snapshot.get("convert_premium_rate"), errors="coerce"),
            "transfer_value": pd.to_numeric(snapshot.get("transfer_value"), errors="coerce"),
            "transfer_price": pd.to_numeric(snapshot.get("transfer_price"), errors="coerce"),
            "amount": pd.to_numeric(snapshot.get("amount"), errors="coerce"),
            "redeem_status": snapshot.get("redeem_status"),
            "redeem_count": snapshot.get("redeem_count"),
            "remaining_size": pd.to_numeric(snapshot.get("remaining_size"), errors="coerce"),
            "listing_date": snapshot.get("listing_date"),
            "source": source,
            "updated_at": updated_at,
        }
    )


def _build_bond_history_map(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    if frame.empty:
        return {}
    histories: dict[str, pd.DataFrame] = {}
    for bond_symbol, rows in frame.groupby("bond_symbol"):
        histories[str(bond_symbol)] = (
            rows.rename(columns={"trade_date": "date"})[["date", "open", "high", "low", "close", "volume"]]
            .reset_index(drop=True)
        )
    return histories


def _build_stock_history_map(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    if frame.empty:
        return {}
    histories: dict[str, pd.DataFrame] = {}
    for stock_symbol, rows in frame.groupby("stock_symbol"):
        histories[str(stock_symbol)] = (
            rows.rename(columns={"trade_date": "date"})[["date", "open", "high", "low", "close", "volume"]]
            .reset_index(drop=True)
        )
    return histories


def _current_run_date() -> str:
    return pd.Timestamp.today().strftime("%Y-%m-%d")


def _build_sim_target_positions(primary_latest_selection: pd.DataFrame) -> pd.DataFrame:
    if primary_latest_selection.empty:
        return pd.DataFrame(
            columns=["bond_symbol", "bond_name", "price", "target_weight", "strategy_id"]
        )
    target_positions = primary_latest_selection.copy()
    target_positions["bond_symbol"] = target_positions["symbol"].astype(str)
    target_positions["price"] = pd.to_numeric(target_positions["price"], errors="coerce").fillna(
        pd.to_numeric(target_positions.get("cb_close"), errors="coerce")
    )
    return target_positions[["bond_symbol", "bond_name", "price", "target_weight", "strategy_id"]]


def run_daily_workflow(base_dir: Path) -> dict:
    settings = Settings(base_dir=base_dir)
    settings.ensure_directories()

    repository = DataRepository(base_dir)
    client = AKShareClient()
    store = SQLiteStore(settings.sqlite_db_path)
    store.initialize_schema()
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
    store.upsert_bond_snapshot(_prepare_snapshot_for_store(bundle.snapshot, bundle.source))
    bond_symbols = rolling_universe["symbol"].dropna().astype(str).tolist()
    stock_symbols = rolling_universe["stock_symbol"].dropna().astype(str).tolist()
    sync_bond_histories(
        store=store,
        client=client,
        bond_symbols=bond_symbols,
        history_days=history_days,
        buffer_days=settings.history_backfill_buffer_days,
    )
    sync_stock_histories(
        store=store,
        client=client,
        stock_symbols=stock_symbols,
        history_days=history_days,
        buffer_days=settings.history_backfill_buffer_days,
    )
    histories = _build_bond_history_map(store.read_bond_daily(bond_symbols))
    stock_histories = _build_stock_history_map(store.read_stock_daily(stock_symbols))
    strategies = build_default_strategy_library()
    strategy_outputs = build_multi_strategy_signal_frames(
        snapshot=rolling_universe,
        histories=histories,
        stock_histories=stock_histories,
        strategies=strategies,
        warmup_days=settings.warmup_days,
    )
    metric_rows: list[dict] = []
    backtests: dict[str, object] = {}
    report_signals: dict[str, pd.DataFrame] = {}

    for strategy_id, strategy in strategies.items():
        payload = strategy_outputs[strategy_id]
        signals = payload["signals"].reset_index(drop=True)
        latest_selection = payload["latest_selection"].reset_index(drop=True)
        backtest_signals = (
            signals
            if not signals.empty
            else _build_cash_signals(strategy_id, strategy.name, strategy.style_tag)
        )
        backtest = run_backtest(backtest_signals, initial_cash=settings.initial_cash)
        summary_row = summarize_equity_curve(backtest.equity_curve)
        summary_row["recent_3m_return"] = _recent_window_return(backtest.equity_curve, window=63)
        summary_row["recent_6m_return"] = _recent_window_return(backtest.equity_curve, window=126)
        summary_row["strategy_id"] = strategy_id
        summary_row["strategy_name"] = strategy.name
        summary_row["style_tag"] = strategy.style_tag
        summary_row["selected_count"] = int(len(latest_selection))
        metric_rows.append(summary_row)
        backtests[strategy_id] = backtest
        report_signals[strategy_id] = backtest_signals

    metrics_frame = pd.DataFrame(metric_rows)
    recommendations = build_strategy_recommendations(metrics_frame).head(3).reset_index(drop=True)
    if recommendations.empty and not metrics_frame.empty:
        recommendations = metrics_frame.sort_values(
            by=["annualized_return", "max_drawdown"],
            ascending=[False, False],
        ).head(1).reset_index(drop=True)
    recommended_strategy_ids = recommendations["strategy_id"].tolist()
    recommended_holdings = pd.concat(
        [
            strategy_outputs[strategy_id]["latest_selection"]
            for strategy_id in recommended_strategy_ids
        ],
        ignore_index=True,
    ) if recommended_strategy_ids else pd.DataFrame()
    run_date = _current_run_date()
    updated_at = datetime.now().isoformat(timespec="seconds")

    metrics_to_store = metrics_frame.merge(
        recommendations[["strategy_id", "recommendation_score"]],
        on="strategy_id",
        how="left",
    )
    metrics_to_store["run_date"] = run_date
    metrics_to_store["updated_at"] = updated_at

    recommendation_rows = recommendations.copy()
    recommendation_rows["run_date"] = run_date
    recommendation_rows["rank_no"] = range(1, len(recommendation_rows) + 1)
    recommendation_rows["updated_at"] = updated_at

    holdings_to_store = recommended_holdings.copy()
    if not holdings_to_store.empty:
        holdings_to_store["run_date"] = run_date
        holdings_to_store["bond_symbol"] = holdings_to_store["symbol"].astype(str)
        holdings_to_store["updated_at"] = updated_at
        holdings_to_store = holdings_to_store[
            [
                "run_date",
                "strategy_id",
                "bond_symbol",
                "bond_name",
                "target_weight",
                "price",
                "score",
                "updated_at",
            ]
        ]

    store.delete_strategy_run(run_date)
    store.upsert_strategy_run(
        metrics_to_store[
            [
                "run_date",
                "strategy_id",
                "strategy_name",
                "style_tag",
                "recommendation_score",
                "annualized_return",
                "max_drawdown",
                "annualized_volatility",
                "sharpe_ratio",
                "recent_3m_return",
                "recent_6m_return",
                "selected_count",
                "updated_at",
            ]
        ]
    )
    store.delete_strategy_holding(run_date)
    if not holdings_to_store.empty:
        store.upsert_strategy_holding(holdings_to_store)
    store.delete_strategy_recommendation(run_date)
    if not recommendation_rows.empty:
        store.upsert_strategy_recommendation(
            recommendation_rows[
                [
                    "run_date",
                    "rank_no",
                    "strategy_id",
                    "strategy_name",
                    "recommendation_score",
                    "updated_at",
                ]
            ]
        )

    metrics_path = repository.write_csv("data/reports/strategy_metrics.csv", metrics_frame)
    recommendations_path = repository.write_csv(
        "data/reports/strategy_recommendations.csv",
        recommendations,
    )
    strategy_holdings_path = repository.write_csv(
        "data/reports/recommended_strategy_holdings.csv",
        recommended_holdings,
    )
    report_page_path = generate_report_page(
        output_path=base_dir / "data" / "reports" / "report.html",
        metrics=metrics_frame,
        recommendations=recommendations,
        holdings=recommended_holdings,
        source=bundle.source,
    )

    primary_strategy_id = recommended_strategy_ids[0] if recommended_strategy_ids else next(iter(strategies))
    primary_latest_selection = strategy_outputs[primary_strategy_id]["latest_selection"].reset_index(drop=True)
    primary_signals = report_signals[primary_strategy_id].reset_index(drop=True)
    primary_backtest = backtests[primary_strategy_id]

    signals_path = repository.write_csv("data/signals/latest_signals.csv", primary_signals)
    selected_path = repository.write_csv("data/processed/selected.csv", primary_latest_selection)
    report_path = write_equity_report(base_dir / "data" / "reports" / "equity_curve.csv", primary_backtest.equity_curve)

    prior_account = store.read_latest_sim_account_before(run_date, SIM_ACCOUNT_ID)
    prior_positions = store.read_latest_sim_positions_before(run_date, SIM_ACCOUNT_ID)
    sim_target_positions = _build_sim_target_positions(primary_latest_selection)
    sim_day = run_sim_account_day(
        run_date=run_date,
        account_id=SIM_ACCOUNT_ID,
        initial_cash=settings.initial_cash,
        prior_account=prior_account,
        prior_positions=prior_positions,
        target_positions=sim_target_positions,
    )
    store.upsert_sim_account(sim_day.account_frame)
    store.delete_sim_positions(run_date, SIM_ACCOUNT_ID)
    if not sim_day.positions_frame.empty:
        store.upsert_sim_positions(sim_day.positions_frame)
    store.delete_sim_trades(run_date, SIM_ACCOUNT_ID)
    if not sim_day.trades_frame.empty:
        store.insert_sim_trades(sim_day.trades_frame)

    sim_account_history = store.read_sim_account_history(SIM_ACCOUNT_ID, run_date, limit=20)
    sim_trade_history = store.read_sim_trade_history(SIM_ACCOUNT_ID, run_date, limit=200)
    strategy_health = build_strategy_health_frame(
        run_date=run_date,
        strategy_metrics=metrics_frame,
        sim_account_history=sim_account_history,
        sim_trade_history=sim_trade_history,
    )
    store.delete_strategy_health(run_date)
    if not strategy_health.empty:
        store.upsert_strategy_health(strategy_health)

    orders = []
    if not sim_day.trades_frame.empty:
        orders = (
            sim_day.trades_frame.loc[sim_day.trades_frame["quantity"].astype(int) > 0, ["bond_symbol", "quantity", "price", "side"]]
            .rename(columns={"bond_symbol": "symbol"})
            .to_dict("records")
        )
    orders_path = repository.write_csv("data/signals/orders.csv", pd.DataFrame(orders))
    store.delete_execution_actions(run_date)
    if not sim_day.trades_frame.empty:
        execution_actions = pd.DataFrame(
            [
                {
                    "run_date": run_date,
                    "strategy_id": row.strategy_id,
                    "bond_symbol": str(row.bond_symbol),
                    "action_type": "rebalance",
                    "side": str(row.side),
                    "price": float(row.price),
                    "quantity": int(row.quantity),
                    "status": str(row.status),
                    "broker_order_id": None,
                    "message": str(row.message),
                    "created_at": updated_at,
                }
                for row in sim_day.trades_frame.itertuples(index=False)
            ]
        )
        store.insert_execution_actions(execution_actions)

    return {
        "status": "ok",
        "source": bundle.source,
        "diagnostics": client.diagnostics,
        "raw_snapshot_path": str(raw_snapshot_path),
        "candidates_path": str(processed_candidates_path),
        "selected_path": str(selected_path),
        "signals_path": str(signals_path),
        "orders_path": str(orders_path),
        "report_path": str(report_path),
        "report_page_path": str(report_page_path),
        "strategy_metrics_path": str(metrics_path),
        "strategy_recommendations_path": str(recommendations_path),
        "strategy_holdings_path": str(strategy_holdings_path),
        "recommended_strategy_ids": recommended_strategy_ids,
        "cash": float(sim_day.account_frame.iloc[0]["cash"]) if not sim_day.account_frame.empty else settings.initial_cash,
        "selected_count": int(len(primary_latest_selection)),
        "backtest_years": settings.backtest_years,
    }
