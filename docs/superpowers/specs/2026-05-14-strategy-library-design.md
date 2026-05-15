## Strategy Library Design

### Goal

Extend the current single-strategy convertible-bond workflow into a multi-strategy research and recommendation system.
Each run should evaluate a fixed pool of strategies on the same data and execution assumptions, rank them with a unified evaluation framework, and output a small recommended set for review or downstream QMT execution.

### Scope

This design covers:

- strategy definition structure
- multi-strategy execution flow
- unified evaluation metrics
- recommendation logic
- anti-overfitting constraints
- output artifacts

This design does not yet cover:

- real QMT API integration details
- intraday execution logic
- parameter search at scale
- machine-learning strategy generation

### Current State

The repository currently has one strategy path:

- basic filtering in `strategy/filters.py`
- factor construction in `strategy/factors.py`
- weighted scoring in `strategy/scoring.py`
- top-N equal-weight selection in `strategy/portfolio.py`

That means the system can only produce one portfolio per run. It cannot compare multiple strategy styles or recommend a best current strategy family.

### Target Design

#### 1. Strategy Definition Layer

Introduce a strategy library where each strategy is a clearly named configuration or class with its own:

- strategy id and human-readable name
- style tag, such as defensive, balanced, momentum, low-volatility
- filter rules
- factor set
- factor weights
- portfolio size
- rebalance frequency or holding convention

Each strategy should be independently understandable and testable. Adding a new strategy should not require rewriting the shared pipeline.

Initial strategy families should include:

- pure double-low
- double-low plus momentum
- double-low plus low-volatility
- double-low plus liquidity preference
- double-low plus strong underlying stock
- double-low plus drawdown control
- defensive low-premium
- aggressive trend-enhanced

The first version should keep the strategy pool fixed and curated rather than dynamically generating large numbers of variants.

#### 2. Unified Execution Layer

Every run should execute all strategies using:

- the same market snapshot
- the same bond and stock history windows
- the same portfolio accounting assumptions
- the same output time boundaries

The execution flow should be:

1. load and clean market data
2. build the rolling feature frame once
3. run each strategy against the same feature frame
4. backtest each strategy with the same engine
5. collect comparable metrics
6. rank strategies and produce recommendations

This avoids hidden differences between strategies caused by inconsistent datasets or execution settings.

#### 3. Unified Evaluation Layer

Each strategy should be evaluated with the same metric set. The baseline metric set should include:

- cumulative return
- annualized return
- maximum drawdown
- annualized volatility
- Sharpe ratio
- Calmar ratio
- win rate
- payoff ratio if available from trade-level reconstruction
- recent 3-month return
- recent 6-month return
- recent 12-month return
- stability measures, such as consistency across subperiods

Metrics should be stored in a per-strategy summary table.

#### 4. Recommendation Layer

The system should not recommend strategies purely by total return.
Instead, it should compute a recommendation score that favors robust current candidates.

The recommendation score should emphasize:

- good long-term return
- acceptable drawdown
- acceptable volatility
- positive recent performance
- cross-period consistency
- low dependence on one isolated performance burst

The default recommendation profile should favor robust strategies over maximum aggression.

The output recommendation list should normally contain the top 3 strategies.
For each recommended strategy, the system should output:

- strategy name
- style tag
- key evaluation metrics
- reason for recommendation
- current target holdings

#### 5. Anti-Overfitting Controls

The design should explicitly reduce false confidence from running many strategies.

Controls:

- use a fixed curated strategy pool in the first version
- reject strategies that fail hard thresholds before recommendation
- compare performance across recent and full-history subperiods
- avoid recommending multiple nearly identical variants unless they are intentionally separate styles
- prefer simple interpretable strategy rules over combinatorial search

Hard rejection examples:

- excessive max drawdown
- obvious recent breakdown
- very unstable subperiod behavior
- too little usable trading history

#### 6. Output Artifacts

Each run should produce:

- a full strategy ranking table
- a recommendation table for top strategies
- current holdings per recommended strategy
- optional human-readable summary text

Expected artifact types:

- strategy metrics CSV
- strategy recommendation CSV
- holdings CSV per recommended strategy or one combined file
- optional markdown report

### Strategy Ranking Philosophy

This system is intended to answer two different questions:

1. Which strategy has historically looked strongest under the shared backtest?
2. Which strategy is the best candidate to follow now?

These are related but not identical. A strategy with the highest long-run return should not automatically be recommended if:

- recent performance has degraded materially
- drawdown is too large
- results are driven by one narrow period

Therefore, the recommendation score should be separate from raw return sorting.

### Proposed Implementation Shape

The likely module split is:

- `strategy/library.py` or similar for strategy definitions
- `strategy/types.py` for strategy schemas
- `strategy/evaluator.py` for metric calculation
- `strategy/recommender.py` for recommendation ranking
- updates in `workflow/run_daily.py` to orchestrate multi-strategy execution

The existing single-strategy functions should be preserved where possible and generalized rather than thrown away.

### Testing Approach

Tests should cover:

- strategy registration and loading
- factor/weight application per strategy
- multi-strategy batch execution
- metric calculation correctness
- recommendation ranking correctness
- output artifact structure

At least one test should verify that two strategies running on the same input frame produce separate, comparable result objects.

### Rollout Plan

Phase 1:

- refactor the current single strategy into one named strategy definition
- introduce strategy library abstraction
- run multiple strategies through the same pipeline

Phase 2:

- add evaluator and recommendation layers
- write ranking and recommendation artifacts

Phase 3:

- connect recommended strategy outputs to the future QMT execution path

### Decisions Captured

- use a fixed strategy pool, not dynamic generation
- prefer robust recommendation over maximum raw return
- recommend a small top set rather than only one winner
- keep the system interpretable and auditable

### Open Assumptions Resolved

- the first version targets approximately 8 to 20 curated strategies
- recommendations default to a robust profile
- the normal output target is top 3 recommended strategies
- all strategies are compared on shared data and shared execution assumptions
