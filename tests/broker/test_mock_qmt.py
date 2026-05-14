from cb_qmt_ai.broker.mock_qmt import MockQmtBroker


def test_mock_qmt_broker_stores_orders() -> None:
    broker = MockQmtBroker(initial_cash=100000)

    broker.place_order(symbol="110001", quantity=10, price=101.0, side="BUY")

    assert broker.get_orders()[0]["symbol"] == "110001"
    assert broker.get_cash() == 98990.0
