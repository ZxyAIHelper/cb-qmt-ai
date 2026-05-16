import pandas as pd

from cb_qmt_ai.sim.account_engine import run_sim_account_day


def test_run_sim_account_day_initializes_and_buys_targets() -> None:
    target_positions = pd.DataFrame(
        [
            {"bond_symbol": "118018", "bond_name": "瑞科转债", "target_weight": 0.5, "price": 100.0, "strategy_id": "s1"},
            {"bond_symbol": "111010", "bond_name": "立昂转债", "target_weight": 0.5, "price": 200.0, "strategy_id": "s1"},
        ]
    )

    result = run_sim_account_day(
        run_date="2026-05-16",
        account_id="default_sim",
        initial_cash=100000.0,
        prior_account=pd.DataFrame(),
        prior_positions=pd.DataFrame(),
        target_positions=target_positions,
    )

    account = result.account_frame.iloc[0].to_dict()
    trades = result.trades_frame.to_dict("records")

    assert account["cash"] < 100000.0
    assert len(trades) == 2
    assert all(trade["status"] == "filled" for trade in trades)


def test_run_sim_account_day_sells_old_position_before_buying() -> None:
    prior_account = pd.DataFrame(
        [
            {
                "run_date": "2026-05-15",
                "account_id": "default_sim",
                "cash": 0.0,
                "market_value": 100000.0,
                "total_asset": 100000.0,
                "nav": 1.0,
            }
        ]
    )
    prior_positions = pd.DataFrame(
        [
            {
                "run_date": "2026-05-15",
                "account_id": "default_sim",
                "bond_symbol": "118018",
                "bond_name": "瑞科转债",
                "quantity": 1000,
                "avg_cost": 100.0,
                "close_price": 100.0,
                "market_value": 100000.0,
                "unrealized_pnl": 0.0,
            }
        ]
    )
    target_positions = pd.DataFrame(
        [
            {"bond_symbol": "111010", "bond_name": "立昂转债", "target_weight": 1.0, "price": 100.0, "strategy_id": "s1"}
        ]
    )

    result = run_sim_account_day(
        run_date="2026-05-16",
        account_id="default_sim",
        initial_cash=100000.0,
        prior_account=prior_account,
        prior_positions=prior_positions,
        target_positions=target_positions,
    )

    trades = result.trades_frame.to_dict("records")
    positions = {row["bond_symbol"]: row for row in result.positions_frame.to_dict("records")}

    assert any(trade["side"] == "SELL" for trade in trades)
    assert "118018" not in positions
    assert positions["111010"]["quantity"] > 0
