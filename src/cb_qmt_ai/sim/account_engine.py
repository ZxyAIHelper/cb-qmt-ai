from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

import pandas as pd


@dataclass
class SimDayResult:
    account_frame: pd.DataFrame
    positions_frame: pd.DataFrame
    trades_frame: pd.DataFrame


def run_sim_account_day(
    run_date: str,
    account_id: str,
    initial_cash: float,
    prior_account: pd.DataFrame,
    prior_positions: pd.DataFrame,
    target_positions: pd.DataFrame,
) -> SimDayResult:
    timestamp = datetime.now().isoformat(timespec="seconds")
    cash = float(prior_account.iloc[0]["cash"]) if not prior_account.empty else float(initial_cash)
    positions: dict[str, dict] = {}
    if not prior_positions.empty:
        for row in prior_positions.to_dict("records"):
            positions[str(row["bond_symbol"])] = {
                "bond_symbol": str(row["bond_symbol"]),
                "bond_name": row.get("bond_name", ""),
                "quantity": int(row.get("quantity", 0)),
                "avg_cost": float(row.get("avg_cost", 0.0)),
            }

    trades: list[dict] = []
    targets = target_positions.copy()
    if not targets.empty:
        targets["bond_symbol"] = targets["bond_symbol"].astype(str)

    target_symbols = set(targets["bond_symbol"].tolist()) if not targets.empty else set()

    # Sell positions not in target set first.
    for bond_symbol in list(positions.keys()):
        if bond_symbol in target_symbols:
            continue
        position = positions.pop(bond_symbol)
        quantity = int(position["quantity"])
        if quantity <= 0:
            continue
        sell_price = _lookup_price(targets, bond_symbol) or float(position["avg_cost"])
        amount = quantity * sell_price
        cash += amount
        trades.append(
            _trade_row(
                run_date=run_date,
                account_id=account_id,
                strategy_id=_lookup_strategy_id(targets, bond_symbol),
                bond_symbol=bond_symbol,
                side="SELL",
                price=sell_price,
                quantity=quantity,
                amount=amount,
                status="filled",
                message="sold obsolete position",
                timestamp=timestamp,
            )
        )

    # Buy target positions.
    if not targets.empty:
        total_asset_base = cash + sum(
            float(position["quantity"]) * float(position["avg_cost"])
            for position in positions.values()
        )
        for row in targets.to_dict("records"):
            bond_symbol = str(row["bond_symbol"])
            price = float(row["price"])
            target_weight = float(row["target_weight"])
            target_amount = total_asset_base * target_weight
            target_quantity = int(target_amount // max(price, 1.0))
            current_quantity = int(positions.get(bond_symbol, {}).get("quantity", 0))
            delta_quantity = target_quantity - current_quantity
            if delta_quantity <= 0:
                continue
            affordable_quantity = int(cash // max(price, 1.0))
            buy_quantity = min(delta_quantity, affordable_quantity)
            if buy_quantity <= 0:
                trades.append(
                    _trade_row(
                        run_date=run_date,
                        account_id=account_id,
                        strategy_id=str(row.get("strategy_id", "")),
                        bond_symbol=bond_symbol,
                        side="BUY",
                        price=price,
                        quantity=0,
                        amount=0.0,
                        status="rejected",
                        message="insufficient cash",
                        timestamp=timestamp,
                    )
                )
                continue
            amount = buy_quantity * price
            cash -= amount
            old_quantity = current_quantity
            old_cost = float(positions.get(bond_symbol, {}).get("avg_cost", 0.0))
            new_quantity = old_quantity + buy_quantity
            avg_cost = ((old_quantity * old_cost) + amount) / new_quantity if new_quantity else 0.0
            positions[bond_symbol] = {
                "bond_symbol": bond_symbol,
                "bond_name": str(row.get("bond_name", "")),
                "quantity": new_quantity,
                "avg_cost": avg_cost,
            }
            trades.append(
                _trade_row(
                    run_date=run_date,
                    account_id=account_id,
                    strategy_id=str(row.get("strategy_id", "")),
                    bond_symbol=bond_symbol,
                    side="BUY",
                    price=price,
                    quantity=buy_quantity,
                    amount=amount,
                    status="filled",
                    message="filled",
                    timestamp=timestamp,
                )
            )

    positions_rows: list[dict] = []
    market_value = 0.0
    for bond_symbol, position in positions.items():
        close_price = _lookup_price(targets, bond_symbol) or float(position["avg_cost"])
        mv = float(position["quantity"]) * close_price
        market_value += mv
        positions_rows.append(
            {
                "run_date": run_date,
                "account_id": account_id,
                "bond_symbol": bond_symbol,
                "bond_name": position["bond_name"],
                "quantity": int(position["quantity"]),
                "avg_cost": float(position["avg_cost"]),
                "close_price": close_price,
                "market_value": mv,
                "unrealized_pnl": mv - float(position["quantity"]) * float(position["avg_cost"]),
                "updated_at": timestamp,
            }
        )

    total_asset = cash + market_value
    prior_total_asset = float(prior_account.iloc[0]["total_asset"]) if not prior_account.empty else float(initial_cash)
    daily_pnl = total_asset - prior_total_asset
    daily_return = (daily_pnl / prior_total_asset) if prior_total_asset else 0.0
    account_row = {
        "run_date": run_date,
        "account_id": account_id,
        "cash": cash,
        "market_value": market_value,
        "total_asset": total_asset,
        "nav": total_asset / float(initial_cash) if initial_cash else 0.0,
        "daily_pnl": daily_pnl,
        "daily_return": daily_return,
        "updated_at": timestamp,
    }
    return SimDayResult(
        account_frame=pd.DataFrame([account_row]),
        positions_frame=pd.DataFrame(positions_rows),
        trades_frame=pd.DataFrame(trades),
    )


def _lookup_price(targets: pd.DataFrame, bond_symbol: str) -> float | None:
    if targets.empty:
        return None
    matches = targets.loc[targets["bond_symbol"].astype(str) == str(bond_symbol)]
    if matches.empty:
        return None
    return float(matches.iloc[0]["price"])


def _lookup_strategy_id(targets: pd.DataFrame, bond_symbol: str) -> str | None:
    if targets.empty:
        return None
    matches = targets.loc[targets["bond_symbol"].astype(str) == str(bond_symbol)]
    if matches.empty:
        return None
    return str(matches.iloc[0].get("strategy_id", ""))


def _trade_row(
    *,
    run_date: str,
    account_id: str,
    strategy_id: str | None,
    bond_symbol: str,
    side: str,
    price: float,
    quantity: int,
    amount: float,
    status: str,
    message: str,
    timestamp: str,
) -> dict:
    return {
        "trade_id": uuid4().hex,
        "run_date": run_date,
        "account_id": account_id,
        "strategy_id": strategy_id,
        "bond_symbol": bond_symbol,
        "side": side,
        "price": price,
        "quantity": quantity,
        "amount": amount,
        "status": status,
        "message": message,
        "created_at": timestamp,
    }
