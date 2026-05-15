import pandas as pd

from cb_qmt_ai.data.akshare_client import AKShareClient
import cb_qmt_ai.data.akshare_client as akshare_client_module


def test_fetch_snapshot_keeps_live_universe_when_redeem_fails(monkeypatch) -> None:
    client = AKShareClient()
    live_universe = pd.DataFrame(
        [
            {
                "symbol": "123126",
                "spot_symbol": "sz123126",
                "bond_name": "瑞丰转债",
                "stock_symbol": "300243",
                "cb_close": 165.0,
                "convert_premium_rate": 12.4,
                "transfer_value": 149.55,
                "transfer_price": 11.64,
                "amount": 25_000_000,
                "stock_momentum_5d": 0.04,
                "listing_date": "2021-09-10",
            }
        ]
    )
    fallback_redeem = pd.DataFrame(
        [{"symbol": "123126", "redeem_status": "正常", "redeem_count": "", "remaining_size": 1.0}]
    )

    monkeypatch.setattr(client, "_fetch_universe_live", lambda: live_universe)
    monkeypatch.setattr(client, "_fetch_redeem_live", lambda: (_ for _ in ()).throw(RuntimeError("redeem down")))
    monkeypatch.setattr(client, "_fallback_redeem", lambda: fallback_redeem)

    result = client.fetch_snapshot()

    assert result.universe.to_dict("records") == live_universe.to_dict("records")
    assert result.redeem.to_dict("records") == fallback_redeem.to_dict("records")
    assert result.source == "partial_fallback"
    assert result.diagnostics["snapshot"]["universe"]["source"] == "live"
    assert result.diagnostics["snapshot"]["redeem"]["source"] == "fallback"
    assert "redeem down" in result.diagnostics["snapshot"]["redeem"]["error"]


def test_fetch_histories_records_per_symbol_diagnostics(monkeypatch) -> None:
    client = AKShareClient()
    live_history = pd.DataFrame(
        [
            {"date": "2026-05-12", "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5, "volume": 1_000},
            {"date": "2026-05-13", "open": 101.0, "high": 102.0, "low": 100.0, "close": 101.5, "volume": 1_100},
        ]
    )

    def fake_fetch(symbol: str) -> pd.DataFrame:
        if symbol == "123126":
            return live_history
        raise RuntimeError(f"history failed for {symbol}")

    monkeypatch.setattr(client, "_fetch_bond_daily", fake_fetch)

    histories = client.fetch_histories(["123126", "118004"], lookback_days=1)

    assert histories["123126"]["close"].tolist() == [100.5, 101.5]
    assert len(histories["118004"]) == 2
    assert client.diagnostics["bond_histories"]["123126"]["source"] == "live"
    assert client.diagnostics["bond_histories"]["118004"]["source"] == "fallback"
    assert "history failed for 118004" in client.diagnostics["bond_histories"]["118004"]["error"]


def test_fetch_histories_retries_transient_failure_before_fallback(monkeypatch) -> None:
    client = AKShareClient()
    live_history = pd.DataFrame(
        [
            {"date": "2026-05-12", "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5, "volume": 1_000},
            {"date": "2026-05-13", "open": 101.0, "high": 102.0, "low": 100.0, "close": 101.5, "volume": 1_100},
        ]
    )
    attempts = {"123126": 0}

    def flaky_fetch(symbol: str) -> pd.DataFrame:
        attempts[symbol] += 1
        if attempts[symbol] == 1:
            raise ConnectionError("transient failure")
        return live_history

    monkeypatch.setattr(client, "_fetch_bond_daily", flaky_fetch)

    histories = client.fetch_histories(["123126"], lookback_days=1)

    assert histories["123126"]["close"].tolist() == [100.5, 101.5]
    assert attempts["123126"] == 2
    assert client.diagnostics["bond_histories"]["123126"]["source"] == "live"
    assert client.diagnostics["bond_histories"]["123126"]["error"] is None


def test_fetch_universe_from_cov_merges_spot_columns_without_overwriting_cb_close(monkeypatch) -> None:
    client = AKShareClient()
    cov = pd.DataFrame(
        [
            {
                "债券代码": "123126",
                "正股代码": "300243",
                "转股溢价率": 12.4,
                "转股价值": 149.55,
                "转股价": 11.64,
                "债券简称": "瑞丰转债",
                "债现价": 165.0,
                "上市时间": "2021-09-10",
            }
        ]
    )
    spot = pd.DataFrame(
        [
            {
                "code": "123126",
                "symbol": "sz123126",
                "trade": 166.0,
                "amount": 25_000_000,
                "name": "瑞丰转债",
            }
        ]
    )

    monkeypatch.setattr(client, "_load_component", lambda scope, name, loader: cov if name == "bond_zh_cov" else spot)

    result = client._fetch_universe_from_cov()

    assert result.loc[0, "cb_close"] == 166.0
    assert result.loc[0, "spot_symbol"] == "sz123126"
    assert result.loc[0, "amount"] == 25_000_000


def test_fetch_stock_histories_uses_sina_daily_source_when_available(monkeypatch) -> None:
    client = AKShareClient()
    sina_history = pd.DataFrame(
        [
            {
                "date": "2026-05-12",
                "open": 10.0,
                "high": 10.5,
                "low": 9.8,
                "close": 10.2,
                "volume": 1000,
                "amount": 10_000,
                "outstanding_share": 1_000_000,
                "turnover": 0.001,
            },
            {
                "date": "2026-05-13",
                "open": 10.2,
                "high": 10.6,
                "low": 10.1,
                "close": 10.4,
                "volume": 1200,
                "amount": 12_000,
                "outstanding_share": 1_000_000,
                "turnover": 0.0012,
            },
        ]
    )

    monkeypatch.setattr(
        akshare_client_module.ak,
        "stock_zh_a_daily",
        lambda symbol, start_date, end_date, adjust: sina_history,
    )
    monkeypatch.setattr(
        akshare_client_module.ak,
        "stock_zh_a_hist",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("eastmoney should not be used")),
    )

    histories = client.fetch_stock_histories(["300243"], lookback_days=1)

    assert histories["300243"]["close"].tolist() == [10.2, 10.4]
    assert client.diagnostics["stock_histories"]["300243"]["source"] == "live"
    assert client.diagnostics["stock_histories"]["300243"]["error"] is None
