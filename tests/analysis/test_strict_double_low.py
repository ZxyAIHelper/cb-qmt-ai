import pandas as pd

from cb_qmt_ai.analysis.strict_double_low import (
    build_strict_double_low_signals,
    normalize_jsl_snapshot,
    summarize_window_metrics,
)


def test_normalize_jsl_snapshot_filters_low_ratings_and_redeem() -> None:
    raw = pd.DataFrame(
        [
            {
                "代码": "110001",
                "转债名称": "保留债",
                "正股代码": "600001",
                "现价": 101.0,
                "转股溢价率": 10.0,
                "转股价值": 92.0,
                "转股价": 12.3,
                "成交额": 2000.0,
                "债券评级": "A+",
                "到期时间": "2029-01-01",
                "剩余年限": 3.0,
                "双低": 111.0,
                "redeem_status": "正常",
            },
            {
                "代码": "110002",
                "转债名称": "低评级债",
                "正股代码": "600002",
                "现价": 99.0,
                "转股溢价率": 5.0,
                "转股价值": 95.0,
                "转股价": 10.0,
                "成交额": 2000.0,
                "债券评级": "BBB",
                "到期时间": "2029-01-01",
                "剩余年限": 3.0,
                "双低": 104.0,
                "redeem_status": "正常",
            },
            {
                "代码": "110003",
                "转债名称": "强赎债",
                "正股代码": "600003",
                "现价": 98.0,
                "转股溢价率": 6.0,
                "转股价值": 94.0,
                "转股价": 10.0,
                "成交额": 2000.0,
                "债券评级": "AA-",
                "到期时间": "2029-01-01",
                "剩余年限": 3.0,
                "双低": 104.0,
                "redeem_status": "已公告强赎",
            },
        ]
    )

    result = normalize_jsl_snapshot(raw, min_credit_rating="A-")

    assert result["symbol"].tolist() == ["110001"]


def test_build_strict_double_low_signals_selects_lowest_double_low_each_day() -> None:
    snapshot = pd.DataFrame(
        [
            {"symbol": "110001", "bond_name": "A", "credit_rating": "AA-", "redeem_status": "正常", "maturity_date": "2029-01-01"},
            {"symbol": "110002", "bond_name": "B", "credit_rating": "AA-", "redeem_status": "正常", "maturity_date": "2029-01-01"},
        ]
    )
    histories = {
        "110001": pd.DataFrame(
            [
                {"date": "2026-01-02", "cb_close": 100.0, "convert_premium_rate": 10.0, "double_low": 110.0, "next_return": 0.01},
                {"date": "2026-01-03", "cb_close": 101.0, "convert_premium_rate": 9.0, "double_low": 110.0, "next_return": 0.00},
            ]
        ),
        "110002": pd.DataFrame(
            [
                {"date": "2026-01-02", "cb_close": 100.0, "convert_premium_rate": 5.0, "double_low": 105.0, "next_return": -0.02},
                {"date": "2026-01-03", "cb_close": 98.0, "convert_premium_rate": 7.0, "double_low": 105.0, "next_return": 0.00},
            ]
        ),
    }

    signals = build_strict_double_low_signals(
        snapshot=snapshot,
        histories=histories,
        start_date="2026-01-01",
        portfolio_size=1,
        min_credit_rating="A-",
    )

    assert signals["symbol"].tolist() == ["110002", "110002"]


def test_summarize_window_metrics_reports_ytd_prev_today_high_low() -> None:
    equity_curve = pd.DataFrame(
        [
            {"date": "2026-01-02", "equity": 100000.0, "portfolio_return": 0.00},
            {"date": "2026-01-03", "equity": 102000.0, "portfolio_return": 0.02},
            {"date": "2026-01-04", "equity": 101000.0, "portfolio_return": -0.00980392156862745},
        ]
    )

    summary = summarize_window_metrics(equity_curve, initial_cash=100000.0)

    assert summary["ytd_return"] == 0.01
    assert summary["previous_return"] == 0.02
    assert round(summary["today_return"], 6) == round(-0.00980392156862745, 6)
    assert summary["high_return"] == 0.02
    assert summary["low_return"] == 0.0
