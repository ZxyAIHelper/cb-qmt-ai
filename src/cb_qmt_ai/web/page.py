from __future__ import annotations


def build_page_html() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>数据库浏览页</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; background: #f5f7fa; color: #1f2933; }
    main { max-width: 1080px; margin: 0 auto; padding: 24px; }
    section { background: #fff; border: 1px solid #d9e2ec; border-radius: 10px; padding: 20px; margin-bottom: 20px; }
    h1, h2 { margin: 0 0 16px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 10px 12px; border-bottom: 1px solid #e4e7eb; text-align: left; }
    th { background: #f5f7fa; }
    .controls { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
    .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
    .card { background: #f5f7fa; padding: 12px; border-radius: 8px; }
    .muted { color: #7b8794; }
  </style>
</head>
<body>
  <main>
    <section>
      <h1>数据库浏览页</h1>
      <div class="controls">
        <label>运行日期 <select id="run-date"></select></label>
        <label>策略 <select id="strategy-id"></select></label>
      </div>
      <div id="overview" class="cards"></div>
    </section>
    <section>
      <h2>策略结果</h2>
      <div id="strategy-results"></div>
    </section>
    <section>
      <h2>模拟账户摘要</h2>
      <div id="account-overview" class="cards"></div>
    </section>
    <section>
      <h2>策略持仓</h2>
      <div id="holdings"></div>
    </section>
    <section>
      <h2>模拟持仓</h2>
      <div id="positions"></div>
    </section>
    <section>
      <h2>执行动作</h2>
      <div id="executions"></div>
    </section>
    <section>
      <h2>策略健康度</h2>
      <div id="strategy-health"></div>
    </section>
    <section>
      <h2>数据库统计</h2>
      <div id="db-stats"></div>
    </section>
  </main>
  <script>
    async function getJson(path) {
      const response = await fetch(path);
      return response.json();
    }
    function renderTable(targetId, rows, columns) {
      const target = document.getElementById(targetId);
      if (!rows.length) {
        target.innerHTML = '<p class="muted">暂无数据。</p>';
        return;
      }
      const head = columns.map(col => `<th>${col.label}</th>`).join('');
      const body = rows.map(row => `<tr>${columns.map(col => `<td>${row[col.key] ?? ''}</td>`).join('')}</tr>`).join('');
      target.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
    }
    function renderOverview(overview) {
      const target = document.getElementById('overview');
      const cards = [
        ['运行日期', overview.run_date || ''],
        ['首选策略', overview.top_strategy_name || ''],
        ['推荐策略数', overview.recommendation_count ?? 0],
        ['执行动作数', overview.execution_count ?? 0]
      ];
      target.innerHTML = cards.map(([label, value]) => `<div class="card"><strong>${label}</strong><div>${value}</div></div>`).join('');
      const stats = overview.db_stats || {};
      document.getElementById('db-stats').innerHTML =
        `<div class="cards">` +
        Object.entries(stats).map(([key, value]) => `<div class="card"><strong>${key}</strong><div>${value ?? ''}</div></div>`).join('') +
        `</div>`;
    }
    function renderAccountOverview(account) {
      const target = document.getElementById('account-overview');
      const cards = [
        ['账户 ID', account.account_id || ''],
        ['现金', account.cash ?? 0],
        ['持仓市值', account.market_value ?? 0],
        ['总资产', account.total_asset ?? 0],
        ['当前净值', account.nav ?? 0],
        ['当日盈亏', account.daily_pnl ?? 0],
        ['当日收益率', account.daily_return ?? 0]
      ];
      target.innerHTML = cards.map(([label, value]) => `<div class="card"><strong>${label}</strong><div>${value}</div></div>`).join('');
    }
    async function loadForDate(runDate) {
      const overview = await getJson(`/api/overview?date=${encodeURIComponent(runDate)}`);
      renderOverview(overview);
      const account = await getJson(`/api/account?date=${encodeURIComponent(runDate)}`);
      renderAccountOverview(account);
      const strategies = await getJson(`/api/strategies?date=${encodeURIComponent(runDate)}`);
      renderTable('strategy-results', strategies.rows || [], [
        { key: 'strategy_name', label: '策略名称' },
        { key: 'strategy_id', label: '策略 ID' },
        { key: 'recommendation_score', label: '推荐分' },
        { key: 'annualized_return', label: '年化收益' },
        { key: 'max_drawdown', label: '最大回撤' },
        { key: 'sharpe_ratio', label: '夏普比率' }
      ]);
      const strategySelect = document.getElementById('strategy-id');
      const rows = strategies.rows || [];
      strategySelect.innerHTML = rows.map(row => `<option value="${row.strategy_id}">${row.strategy_name}</option>`).join('');
      if (rows.length) {
        await loadHoldings(runDate, strategySelect.value || rows[0].strategy_id);
      } else {
        renderTable('holdings', [], []);
      }
      const executions = await getJson(`/api/executions?date=${encodeURIComponent(runDate)}`);
      renderTable('executions', executions.rows || [], [
        { key: 'strategy_id', label: '策略 ID' },
        { key: 'bond_symbol', label: '转债代码' },
        { key: 'action_type', label: '动作类型' },
        { key: 'side', label: '方向' },
        { key: 'price', label: '价格' },
        { key: 'quantity', label: '数量' },
        { key: 'status', label: '状态' },
        { key: 'message', label: '备注' }
      ]);
      const positions = await getJson(`/api/positions?date=${encodeURIComponent(runDate)}`);
      renderTable('positions', positions.rows || [], [
        { key: 'bond_symbol', label: '转债代码' },
        { key: 'bond_name', label: '转债名称' },
        { key: 'quantity', label: '持仓数量' },
        { key: 'avg_cost', label: '持仓成本' },
        { key: 'close_price', label: '最新价格' },
        { key: 'market_value', label: '市值' },
        { key: 'unrealized_pnl', label: '浮盈亏' }
      ]);
      const health = await getJson(`/api/health?date=${encodeURIComponent(runDate)}`);
      renderTable('strategy-health', health.rows || [], [
        { key: 'strategy_name', label: '策略名称' },
        { key: 'recent_20d_backtest_return', label: '近20日回测收益' },
        { key: 'recent_20d_sim_return', label: '近20日模拟收益' },
        { key: 'return_gap', label: '收益偏差' },
        { key: 'recent_20d_execution_fill_rate', label: '执行成功率' },
        { key: 'recent_20d_max_drawdown', label: '近20日最大回撤' },
        { key: 'health_status', label: '状态' }
      ]);
    }
    async function loadHoldings(runDate, strategyId) {
      const holdings = await getJson(`/api/holdings?date=${encodeURIComponent(runDate)}&strategy_id=${encodeURIComponent(strategyId)}`);
      renderTable('holdings', holdings.rows || [], [
        { key: 'bond_symbol', label: '转债代码' },
        { key: 'bond_name', label: '转债名称' },
        { key: 'target_weight', label: '目标权重' },
        { key: 'price', label: '价格' },
        { key: 'score', label: '分数' }
      ]);
    }
    async function boot() {
      const payload = await getJson('/api/dates');
      const runDateSelect = document.getElementById('run-date');
      runDateSelect.innerHTML = (payload.dates || []).map(date => `<option value="${date}">${date}</option>`).join('');
      runDateSelect.addEventListener('change', () => loadForDate(runDateSelect.value));
      document.getElementById('strategy-id').addEventListener('change', (event) => loadHoldings(runDateSelect.value, event.target.value));
      if (payload.latest) {
        runDateSelect.value = payload.latest;
        await loadForDate(payload.latest);
      }
    }
    boot();
  </script>
</body>
</html>"""
