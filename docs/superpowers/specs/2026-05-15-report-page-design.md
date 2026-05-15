## Report Page Design

### Goal

Add a simple local web page for visually inspecting the latest strategy results without introducing a full frontend stack.

The page should be generated from the workflow output CSV files and should help the user quickly answer:

- which strategy is currently recommended
- how the strategies compare on key metrics
- what the current recommended strategy is holding

### Scope

This design covers:

- a generated single-file HTML report
- lightweight styling
- minimal client-side interactivity
- data flow from existing CSV outputs

This design does not cover:

- a persistent web server
- a React/Vite frontend
- authentication or multi-user access
- historical report archive browsing

### Current Project Context

The repository is currently Python-first and does not contain a frontend framework or web application scaffold.

The strategy workflow now writes:

- `data/reports/strategy_metrics.csv`
- `data/reports/strategy_recommendations.csv`
- `data/reports/recommended_strategy_holdings.csv`
- `data/reports/equity_curve.csv`

That makes a static generated report the lightest solution.

### Chosen Approach

Use Python to generate one self-contained HTML file after each workflow run.

The HTML file should include:

- embedded data serialized from the latest CSV files
- minimal CSS for readability
- minimal vanilla JavaScript for table sorting and strategy selection

No additional frontend build step should be required.

### Page Structure

#### 1. Top Summary

Show a compact summary strip with:

- generation date
- data source
- primary recommended strategy
- recommendation score
- annualized return
- max drawdown
- Sharpe ratio

This gives immediate context without requiring the user to scan the tables first.

#### 2. Strategy Ranking Table

Show a simple sortable table with one row per strategy and at least these columns:

- strategy name
- style tag
- recommendation score
- annualized return
- max drawdown
- annualized volatility
- Sharpe ratio
- recent 3-month return
- recent 6-month return
- selected count

Sorting should be client-side only and should work by clicking the header.

#### 3. Recommended Strategy Holdings

Show holdings for the recommended strategies, defaulting to the top recommended one.

This section should include:

- a small strategy selector
- a table of holdings for the selected strategy

The holdings table should display:

- symbol
- bond name
- target weight
- price
- score
- double low
- convert premium rate
- bond momentum 20d
- stock momentum 20d

### Data Flow

The page should be generated from the latest workflow outputs:

- strategy metrics from `strategy_metrics.csv`
- strategy recommendations from `strategy_recommendations.csv`
- holdings from `recommended_strategy_holdings.csv`

The generator should read those files, build a compact JSON payload, and embed that payload directly in the HTML.

### Output

The workflow should generate a report file in a predictable path, for example:

- `data/reports/report.html`

The file should open directly in a browser without requiring a server.

### UX Direction

The UI should stay intentionally simple:

- plain background
- readable typography
- clean spacing
- subtle table styling
- no heavy animations
- no dashboard clutter

It should feel practical, not polished for marketing.

### Error Handling

If one or more source CSV files are missing or empty:

- the generator should still produce an HTML file
- the missing section should show a clear fallback message
- the workflow should not crash unless the missing file indicates a true upstream failure

### Testing

Tests should verify:

- HTML generation succeeds from representative CSV inputs
- generated HTML contains the expected strategy and holdings sections
- embedded data includes the primary recommendation and recommended holdings
- missing or empty input files degrade gracefully

### Implementation Shape

Likely implementation units:

- one small report generator module under `src/cb_qmt_ai/`
- workflow integration in `run_daily.py`
- one or more tests covering HTML generation and workflow output

### Decisions Captured

- use a static generated page, not a server
- use one HTML file with embedded data
- use minimal vanilla JS only
- optimize for usefulness and low maintenance over visual ambition
