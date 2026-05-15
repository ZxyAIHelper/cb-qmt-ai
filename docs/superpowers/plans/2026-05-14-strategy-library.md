# Strategy Library Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the current single-strategy workflow into a fixed multi-strategy library that runs all strategies on shared data, evaluates them with shared metrics, and recommends the top current strategies.

**Architecture:** Introduce a strategy definition layer, then generalize the current pipeline so one feature frame can feed multiple strategies. Add a shared evaluator and recommender, then update the daily workflow to emit strategy ranking artifacts and top-strategy holdings.

**Tech Stack:** Python 3.9, pandas, pytest, existing cb_qmt_ai data/backtest/workflow modules

---

## File Structure

- Create: `src/cb_qmt_ai/strategy/types.py`
- Create: `src/cb_qmt_ai/strategy/library.py`
- Create: `src/cb_qmt_ai/strategy/recommender.py`
- Create: `tests/strategy/test_library.py`
- Create: `tests/strategy/test_recommender.py`
- Modify: `src/cb_qmt_ai/strategy/portfolio.py`
- Modify: `src/cb_qmt_ai/backtest/metrics.py`
- Modify: `src/cb_qmt_ai/data/pipeline.py`
- Modify: `src/cb_qmt_ai/workflow/run_daily.py`
- Modify: `tests/backtest/test_engine.py`
- Modify: `tests/data/test_pipeline.py`
- Modify: `tests/workflow/test_run_daily.py`

### Task 1: Introduce strategy definitions and refactor the current scoring path into a named baseline strategy

**Files:**
- Create: `src/cb_qmt_ai/strategy/types.py`
- Create: `src/cb_qmt_ai/strategy/library.py`
- Modify: `src/cb_qmt_ai/strategy/portfolio.py`
- Create: `tests/strategy/test_library.py`

- [ ] **Step 1: Write the failing tests for strategy registration and baseline selection**

```python
from cb_qmt_ai.strategy.library import build_default_strategy_library
from cb_qmt_ai.strategy.portfolio import select_portfolio_for_strategy


def test_default_strategy_library_contains_named_strategies():
    library = build_default_strategy_library()

    assert "baseline_multi_factor" in library
    assert "pure_double_low" in library
    assert "double_low_momentum" in library


def test_select_portfolio_for_strategy_returns_top_rows_by_strategy_score(sample_factor_frame):
    library = build_default_strategy_library()
    baseline = library["baseline_multi_factor"]

    selected = select_portfolio_for_strategy(sample_factor_frame, baseline)

    assert list(selected.columns).count("strategy_id") == 1
    assert selected["strategy_id"].iloc[0] == "baseline_multi_factor"
    assert len(selected) == baseline.portfolio_size
```

- [ ] **Step 2: Run the tests to verify the new interfaces do not exist yet**

Run: `pytest tests/strategy/test_library.py -v`
Expected: FAIL with import or attribute errors for `build_default_strategy_library` and `select_portfolio_for_strategy`

- [ ] **Step 3: Add strategy schema and a fixed default strategy library**

```python
from dataclasses import dataclass, field


@dataclass(frozen=True)
class StrategyDefinition:
    strategy_id: str
    name: str
    style_tag: str
    portfolio_size: int
    min_amount: float
    min_listing_age_days: int | None = None
    exclude_redeem: bool = True
    factor_weights: dict[str, float] = field(default_factory=dict)
```

```python
from cb_qmt_ai.strategy.types import StrategyDefinition


def build_default_strategy_library() -> dict[str, StrategyDefinition]:
    return {
        "baseline_multi_factor": StrategyDefinition(
            strategy_id="baseline_multi_factor",
            name="Baseline Multi-Factor",
            style_tag="balanced",
            portfolio_size=5,
            min_amount=1_000_000,
            min_listing_age_days=60,
            factor_weights={
                "double_low": 0.28,
                "convert_premium_rate": 0.18,
                "price_to_conversion": 0.12,
                "bond_momentum_20d": 0.08,
                "bond_momentum_60d": 0.05,
                "stock_momentum_20d": 0.05,
                "volatility_20d": 0.06,
                "max_drawdown_60d": 0.04,
                "price_percentile_60d": 0.03,
                "rsi_14": 0.03,
                "pure_bond_premium_rate": 0.03,
                "avg_volume_20d": 0.05,
                "remaining_size": 0.02,
                "listing_age_days": 0.01,
            },
        ),
        "pure_double_low": StrategyDefinition(
            strategy_id="pure_double_low",
            name="Pure Double Low",
            style_tag="defensive",
            portfolio_size=5,
            min_amount=1_000_000,
            min_listing_age_days=60,
            factor_weights={"double_low": 0.70, "convert_premium_rate": 0.20, "avg_volume_20d": 0.10},
        ),
        "double_low_momentum": StrategyDefinition(
            strategy_id="double_low_momentum",
            name="Double Low Momentum",
            style_tag="balanced",
            portfolio_size=5,
            min_amount=1_000_000,
            min_listing_age_days=60,
            factor_weights={
                "double_low": 0.35,
                "convert_premium_rate": 0.15,
                "bond_momentum_20d": 0.20,
                "stock_momentum_20d": 0.15,
                "avg_volume_20d": 0.10,
                "volatility_20d": 0.05,
            },
        ),
    }
```

- [ ] **Step 4: Generalize portfolio selection to accept a strategy definition**

```python
from cb_qmt_ai.strategy.scoring import score_candidates


def select_portfolio_for_strategy(frame, strategy):
    scored = score_candidates(frame, factor_weights=strategy.factor_weights)
    selected = scored.sort_values("score").head(strategy.portfolio_size).reset_index(drop=True)
    selected["strategy_id"] = strategy.strategy_id
    selected["strategy_name"] = strategy.name
    selected["style_tag"] = strategy.style_tag
    return selected
```

- [ ] **Step 5: Run the strategy tests and the existing scoring tests**

Run: `pytest tests/strategy/test_library.py tests/strategy/test_scoring.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/cb_qmt_ai/strategy/types.py src/cb_qmt_ai/strategy/library.py src/cb_qmt_ai/strategy/portfolio.py tests/strategy/test_library.py
git commit -m "feat: add fixed strategy library"
```

### Task 2: Make scoring and pipeline execution strategy-aware across a shared feature frame

**Files:**
- Modify: `src/cb_qmt_ai/strategy/scoring.py`
- Modify: `src/cb_qmt_ai/data/pipeline.py`
- Modify: `tests/data/test_pipeline.py`

- [ ] **Step 1: Write failing tests for multi-strategy signal generation**

```python
from cb_qmt_ai.data.pipeline import build_multi_strategy_signal_frames
from cb_qmt_ai.strategy.library import build_default_strategy_library


def test_build_multi_strategy_signal_frames_returns_one_result_per_strategy(sample_snapshot, sample_histories, sample_stock_histories):
    strategies = build_default_strategy_library()

    outputs = build_multi_strategy_signal_frames(
        snapshot=sample_snapshot,
        histories=sample_histories,
        stock_histories=sample_stock_histories,
        strategies=strategies,
        warmup_days=20,
    )

    assert set(outputs.keys()) == set(strategies.keys())
    assert all("strategy_id" in value["signals"].columns for value in outputs.values())
```

- [ ] **Step 2: Run the pipeline test to verify the new function is missing**

Run: `pytest tests/data/test_pipeline.py::test_build_multi_strategy_signal_frames_returns_one_result_per_strategy -v`
Expected: FAIL with import or attribute error for `build_multi_strategy_signal_frames`

- [ ] **Step 3: Update scoring to accept per-strategy factor weights**

```python
def score_candidates(frame: pd.DataFrame, factor_weights: dict[str, float] | None = None) -> pd.DataFrame:
    result = frame.copy()
    weights = factor_weights or {
        "double_low": 0.28,
        "convert_premium_rate": 0.18,
        "price_to_conversion": 0.12,
        "bond_momentum_20d": 0.08,
        "bond_momentum_60d": 0.05,
        "stock_momentum_20d": 0.05,
        "volatility_20d": 0.06,
        "max_drawdown_60d": 0.04,
        "price_percentile_60d": 0.03,
        "rsi_14": 0.03,
        "pure_bond_premium_rate": 0.03,
        "avg_volume_20d": 0.05,
        "remaining_size": 0.02,
        "listing_age_days": 0.01,
    }
    result["score"] = 0.0
    for factor_name, weight in weights.items():
        ascending = factor_name not in {"bond_momentum_20d", "bond_momentum_60d", "stock_momentum_20d", "avg_volume_20d", "remaining_size", "listing_age_days"}
        if factor_name in {"avg_volume_20d", "remaining_size", "listing_age_days"}:
            ascending = False
        result["score"] += weight * _rank_series(result[factor_name], ascending=ascending)
    return result
```

- [ ] **Step 4: Add a shared multi-strategy signal builder without duplicating feature-frame generation**

```python
def build_multi_strategy_signal_frames(snapshot, histories, stock_histories, strategies, warmup_days):
    feature_frame = _build_feature_frame(snapshot, histories, stock_histories, warmup_days)
    outputs = {}
    for strategy_id, strategy in strategies.items():
        signal_frames = []
        latest_selection = pd.DataFrame()
        for current_date, day_frame in feature_frame.groupby("date"):
            prepared = prepare_candidates_for_strategy(day_frame, strategy).copy()
            if prepared.empty:
                continue
            prepared["target_weight"] = 1 / len(prepared)
            prepared["date"] = current_date
            signal_frames.append(prepared)
            latest_selection = prepared
        signals = pd.concat(signal_frames, ignore_index=True) if signal_frames else pd.DataFrame()
        outputs[strategy_id] = {"signals": signals, "latest_selection": latest_selection.reset_index(drop=True)}
    return outputs
```

- [ ] **Step 5: Run the pipeline tests**

Run: `pytest tests/data/test_pipeline.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/cb_qmt_ai/strategy/scoring.py src/cb_qmt_ai/data/pipeline.py tests/data/test_pipeline.py
git commit -m "feat: add multi-strategy pipeline execution"
```

### Task 3: Add shared strategy evaluation metrics and recommendation ranking

**Files:**
- Modify: `src/cb_qmt_ai/backtest/metrics.py`
- Create: `src/cb_qmt_ai/strategy/recommender.py`
- Create: `tests/strategy/test_recommender.py`
- Modify: `tests/backtest/test_engine.py`

- [ ] **Step 1: Write failing tests for metrics summary and recommendation ranking**

```python
from cb_qmt_ai.backtest.metrics import summarize_equity_curve
from cb_qmt_ai.strategy.recommender import build_strategy_recommendations


def test_summarize_equity_curve_returns_required_fields(sample_equity_curve):
    summary = summarize_equity_curve(sample_equity_curve)

    assert {"total_return", "annualized_return", "max_drawdown", "annualized_volatility", "sharpe_ratio"}.issubset(summary.keys())


def test_build_strategy_recommendations_prefers_balanced_recently_healthy_strategy():
    metrics = pd.DataFrame(
        [
            {"strategy_id": "stable", "total_return": 0.35, "annualized_return": 0.12, "max_drawdown": -0.08, "annualized_volatility": 0.10, "recent_3m_return": 0.04, "recent_6m_return": 0.07},
            {"strategy_id": "hot_but_risky", "total_return": 0.42, "annualized_return": 0.16, "max_drawdown": -0.28, "annualized_volatility": 0.28, "recent_3m_return": -0.02, "recent_6m_return": 0.01},
        ]
    )

    ranked = build_strategy_recommendations(metrics)

    assert ranked.iloc[0]["strategy_id"] == "stable"
```

- [ ] **Step 2: Run the new tests to verify the interfaces do not exist**

Run: `pytest tests/strategy/test_recommender.py tests/backtest/test_engine.py -v`
Expected: FAIL with import or attribute errors for `summarize_equity_curve` or `build_strategy_recommendations`

- [ ] **Step 3: Expand backtest metrics into a strategy summary helper**

```python
def summarize_equity_curve(equity_curve: pd.DataFrame) -> dict[str, float]:
    returns = equity_curve["portfolio_return"].fillna(0.0)
    total = total_return(equity_curve) if not equity_curve.empty else 0.0
    annualized_return = (1 + total) ** (252 / max(len(equity_curve), 1)) - 1 if len(equity_curve) else 0.0
    annualized_volatility = returns.std(ddof=0) * (252 ** 0.5) if len(returns) else 0.0
    running_max = equity_curve["equity"].cummax()
    drawdowns = equity_curve["equity"].div(running_max).sub(1.0)
    max_drawdown = float(drawdowns.min()) if len(drawdowns) else 0.0
    sharpe_ratio = annualized_return / annualized_volatility if annualized_volatility else 0.0
    return {
        "total_return": total,
        "annualized_return": annualized_return,
        "max_drawdown": max_drawdown,
        "annualized_volatility": annualized_volatility,
        "sharpe_ratio": sharpe_ratio,
    }
```

- [ ] **Step 4: Add recommendation ranking that favors robust strategies over raw return**

```python
def build_strategy_recommendations(metrics: pd.DataFrame) -> pd.DataFrame:
    ranked = metrics.copy()
    ranked = ranked[ranked["max_drawdown"] >= -0.30].copy()
    ranked["recommendation_score"] = (
        0.30 * ranked["annualized_return"].rank(pct=True, ascending=False)
        + 0.20 * ranked["max_drawdown"].rank(pct=True, ascending=False)
        + 0.15 * ranked["annualized_volatility"].rank(pct=True, ascending=True)
        + 0.20 * ranked["recent_3m_return"].rank(pct=True, ascending=False)
        + 0.15 * ranked["recent_6m_return"].rank(pct=True, ascending=False)
    )
    return ranked.sort_values("recommendation_score", ascending=False).reset_index(drop=True)
```

- [ ] **Step 5: Run the metrics and recommender tests**

Run: `pytest tests/strategy/test_recommender.py tests/backtest/test_engine.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/cb_qmt_ai/backtest/metrics.py src/cb_qmt_ai/strategy/recommender.py tests/strategy/test_recommender.py tests/backtest/test_engine.py
git commit -m "feat: add strategy evaluation and recommendation ranking"
```

### Task 4: Wire the daily workflow to run all strategies and emit ranking artifacts

**Files:**
- Modify: `src/cb_qmt_ai/workflow/run_daily.py`
- Modify: `tests/workflow/test_run_daily.py`

- [ ] **Step 1: Write the failing workflow test for strategy metrics and recommendation outputs**

```python
def test_run_daily_workflow_writes_strategy_reports(tmp_path, monkeypatch):
    summary = run_daily_workflow(base_dir=tmp_path)

    assert summary["status"] == "ok"
    assert "strategy_metrics_path" in summary
    assert "strategy_recommendations_path" in summary
    assert "recommended_strategy_ids" in summary
```

- [ ] **Step 2: Run the workflow test to verify the summary shape is still single-strategy**

Run: `pytest tests/workflow/test_run_daily.py::test_run_daily_workflow_writes_strategy_reports -v`
Expected: FAIL because the new summary keys and files do not exist

- [ ] **Step 3: Update the workflow to execute the strategy library and collect comparable outputs**

```python
strategies = build_default_strategy_library()
strategy_outputs = build_multi_strategy_signal_frames(
    snapshot=rolling_universe,
    histories=histories,
    stock_histories=stock_histories,
    strategies=strategies,
    warmup_days=settings.warmup_days,
)

metric_rows = []
recommendation_holdings = []
for strategy_id, payload in strategy_outputs.items():
    signals = payload["signals"]
    latest_selection = payload["latest_selection"]
    if signals.empty:
        continue
    backtest = run_backtest(signals, initial_cash=settings.initial_cash)
    summary_row = summarize_equity_curve(backtest.equity_curve)
    summary_row["strategy_id"] = strategy_id
    summary_row["strategy_name"] = latest_selection["strategy_name"].iloc[0]
    summary_row["style_tag"] = latest_selection["style_tag"].iloc[0]
    metric_rows.append(summary_row)
```

- [ ] **Step 4: Write strategy metrics, recommendations, and top-strategy holdings artifacts**

```python
metrics_frame = pd.DataFrame(metric_rows)
recommendations = build_strategy_recommendations(metrics_frame).head(3)
metrics_path = repository.write_csv("data/reports/strategy_metrics.csv", metrics_frame)
recommendations_path = repository.write_csv("data/reports/strategy_recommendations.csv", recommendations)

top_strategy_ids = recommendations["strategy_id"].tolist()
top_holdings = pd.concat(
    [strategy_outputs[strategy_id]["latest_selection"] for strategy_id in top_strategy_ids],
    ignore_index=True,
)
top_holdings_path = repository.write_csv("data/reports/recommended_strategy_holdings.csv", top_holdings)
```

- [ ] **Step 5: Keep backward compatibility for the existing single top strategy outputs**

```python
primary_strategy_id = recommendations.iloc[0]["strategy_id"]
primary_latest_selection = strategy_outputs[primary_strategy_id]["latest_selection"]
signals_path = repository.write_csv("data/signals/latest_signals.csv", strategy_outputs[primary_strategy_id]["signals"])
selected_path = repository.write_csv("data/processed/selected.csv", primary_latest_selection)
```

- [ ] **Step 6: Run workflow and integration tests**

Run: `pytest tests/workflow/test_run_daily.py tests/data/test_pipeline.py tests/strategy/test_library.py tests/strategy/test_recommender.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add src/cb_qmt_ai/workflow/run_daily.py tests/workflow/test_run_daily.py
git commit -m "feat: emit multi-strategy reports from daily workflow"
```

### Task 5: Finish verification and update user-facing documentation

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update README to describe the strategy library outputs**

```markdown
## Strategy Library Outputs

- `data/reports/strategy_metrics.csv`: metrics for every configured strategy
- `data/reports/strategy_recommendations.csv`: top recommended strategies ranked by robust recommendation score
- `data/reports/recommended_strategy_holdings.csv`: current holdings for recommended strategies
```

- [ ] **Step 2: Run the end-to-end workflow**

Run: `PYTHONPATH=src .venv/bin/python -m cb_qmt_ai.cli`
Expected: exit cleanly and write strategy metrics, recommendations, recommended holdings, and the primary strategy outputs

- [ ] **Step 3: Run the full test suite**

Run: `pytest tests -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add README.md data/reports/strategy_metrics.csv data/reports/strategy_recommendations.csv data/reports/recommended_strategy_holdings.csv
git commit -m "docs: describe multi-strategy strategy-library outputs"
```
