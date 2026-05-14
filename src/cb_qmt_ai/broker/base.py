from __future__ import annotations

from abc import ABC, abstractmethod


class BrokerBase(ABC):
    @abstractmethod
    def place_order(self, symbol: str, quantity: int, price: float, side: str) -> None:
        raise NotImplementedError

