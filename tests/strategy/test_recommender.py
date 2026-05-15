import pandas as pd

from cb_qmt_ai.strategy.recommender import build_strategy_recommendations


def test_build_strategy_recommendations_prefers_balanced_recently_healthy_strategy() -> None:
    metrics = pd.DataFrame(
        [
            {
                "strategy_id": "stable",
                "total_return": 0.35,
                "annualized_return": 0.12,
                "max_drawdown": -0.08,
                "annualized_volatility": 0.10,
                "recent_3m_return": 0.04,
                "recent_6m_return": 0.07,
            },
            {
                "strategy_id": "hot_but_risky",
                "total_return": 0.42,
                "annualized_return": 0.16,
                "max_drawdown": -0.28,
                "annualized_volatility": 0.28,
                "recent_3m_return": -0.02,
                "recent_6m_return": 0.01,
            },
        ]
    )

    ranked = build_strategy_recommendations(metrics)

    assert ranked.iloc[0]["strategy_id"] == "stable"


def test_build_strategy_recommendations_handles_schema_less_empty_input() -> None:
    ranked = build_strategy_recommendations(pd.DataFrame())

    assert ranked.empty
    assert "recommendation_score" in ranked.columns
