from pathlib import Path

import pandas as pd

from cb_qmt_ai.reporting import generate_report_page


def test_generate_report_page_writes_html_with_summary_and_tables(tmp_path: Path) -> None:
    metrics = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "strategy_name": "Pure Double Low",
                "style_tag": "defensive",
                "annualized_return": 0.17,
                "max_drawdown": -0.27,
                "annualized_volatility": 0.16,
                "sharpe_ratio": 1.09,
                "recent_3m_return": 0.26,
                "recent_6m_return": 0.44,
                "selected_count": 5,
            }
        ]
    )
    recommendations = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "strategy_name": "Pure Double Low",
                "recommendation_score": 0.81,
            }
        ]
    )
    holdings = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "symbol": "118041",
                "bond_name": "星球转债",
                "target_weight": 0.2,
                "price": 154.828,
                "score": 0.09,
            }
        ]
    )
    output_path = tmp_path / "report.html"

    generate_report_page(
        output_path=output_path,
        metrics=metrics,
        recommendations=recommendations,
        holdings=holdings,
        source="live",
    )

    html = output_path.read_text(encoding="utf-8")
    assert "Strategy Ranking" in html
    assert "Pure Double Low" in html
    assert "Recommended Holdings" in html
    assert "118041" in html


def test_generate_report_page_serializes_timestamp_values(tmp_path: Path) -> None:
    metrics = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "strategy_name": "Pure Double Low",
                "style_tag": "defensive",
                "annualized_return": 0.17,
                "max_drawdown": -0.27,
                "annualized_volatility": 0.16,
                "sharpe_ratio": 1.09,
                "recent_3m_return": 0.26,
                "recent_6m_return": 0.44,
                "selected_count": 5,
            }
        ]
    )
    recommendations = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "strategy_name": "Pure Double Low",
                "recommendation_score": 0.81,
            }
        ]
    )
    holdings = pd.DataFrame(
        [
            {
                "strategy_id": "pure_double_low",
                "symbol": "118041",
                "bond_name": "星球转债",
                "target_weight": 0.2,
                "price": 154.828,
                "score": 0.09,
                "trade_date": pd.Timestamp("2026-05-15"),
            }
        ]
    )
    output_path = tmp_path / "report.html"

    generate_report_page(
        output_path=output_path,
        metrics=metrics,
        recommendations=recommendations,
        holdings=holdings,
        source="live",
    )

    html = output_path.read_text(encoding="utf-8")
    assert '"trade_date": "2026-05-15"' in html
