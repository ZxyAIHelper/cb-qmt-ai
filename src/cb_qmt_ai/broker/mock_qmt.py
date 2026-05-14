from __future__ import annotations

from cb_qmt_ai.broker.base import BrokerBase


class MockQmtBroker(BrokerBase):
    def __init__(self, initial_cash: float) -> None:
        self.cash = initial_cash
        self.orders: list[dict] = []

    def place_order(self, symbol: str, quantity: int, price: float, side: str) -> None:
        self.orders.append(
            {"symbol": symbol, "quantity": quantity, "price": price, "side": side}
        )
        if side == "BUY":
            self.cash -= quantity * price
        elif side == "SELL":
            self.cash += quantity * price

    def get_orders(self) -> list[dict]:
        return self.orders

    def get_cash(self) -> float:
        return self.cash

