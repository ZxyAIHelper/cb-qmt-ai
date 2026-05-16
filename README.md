# cb-qmt-ai

`cb-qmt-ai` 是一个面向 A 股可转债的日频研究与模拟执行项目，围绕“数据抓取 -> 候选池构建 -> 多策略回测 -> 推荐策略生成 -> QMT 模拟执行 -> SQLite 可视化查看”搭建了一条可重复运行的研究流水线。

适合用来做：

- 可转债多因子轮动原型研究
- 日频历史回测与策略对比
- 信号落地前的模拟执行联调
- 本地 SQLite 数据缓存和结果浏览

## Features

- 使用 AKShare 获取可转债与正股日频数据
- 构建可转债候选池，并支持双低与动量增强类策略
- 内置多策略库，统一输出指标、推荐排序与持仓
- 运行 3 年滚动回测，生成净值与绩效报告
- 将市场快照、历史数据、策略结果写入 SQLite
- 提供本地数据库浏览页，查看每日策略结果、持仓和执行动作
- 当外部数据接口不可用时，可回退到样例流程，方便开发验证

## Project Structure

```text
src/cb_qmt_ai/
├── backtest/    # 回测引擎、指标统计、报告输出
├── broker/      # QMT 模拟执行适配层
├── data/        # 数据抓取、缓存、SQLite 存储
├── strategy/    # 因子、过滤器、打分和策略库
├── web/         # 本地 SQLite 浏览页
├── workflow/    # 每日工作流入口
└── cli.py       # 命令行启动入口
```

## Quick Start

### 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Run tests

```bash
pytest tests -v
```

### 3. Run the daily workflow

```bash
PYTHONPATH=src python -m cb_qmt_ai.cli
```

这一步会自动完成：

- 市场快照抓取
- 候选池构建
- 历史数据补齐与 SQLite 缓存
- 多策略回测与推荐
- 信号、委托和报告输出

## Local Database Browser

启动本地浏览页：

```bash
PYTHONPATH=src python -m cb_qmt_ai.web.app
```

然后访问 [http://127.0.0.1:8000](http://127.0.0.1:8000)。

页面支持查看：

- 按 `run_date` 切换的策略运行结果
- 推荐策略持仓明细
- 模拟执行动作
- 数据库整体概览

## Output Artifacts

运行后会在本地产生以下目录和文件：

- `data/raw/`：原始市场快照
- `data/processed/`：候选池与选中标的
- `data/signals/`：最新信号与模拟委托
- `data/reports/`：回测净值、指标汇总与 HTML 报告
- `data/sqlite/`：SQLite 主数据与策略运行结果

重点输出包括：

- `data/reports/strategy_metrics.csv`
- `data/reports/strategy_recommendations.csv`
- `data/reports/recommended_strategy_holdings.csv`
- `data/reports/report.html`
- `data/signals/latest_signals.csv`
- `data/signals/orders.csv`
- `data/reports/equity_curve.csv`

## Built-in Strategy Library

当前默认策略库包含：

- `baseline_multi_factor`
- `pure_double_low`
- `double_low_momentum`

当前因子注册表已覆盖：

- `double_low`
- `price_to_conversion`
- `listing_age_days`
- `bond_momentum_5d/10d/20d/60d`
- `stock_momentum_5d/10d/20d/60d`
- `volatility_5d/20d/60d`
- `avg_volume_5d/20d/60d`
- `max_drawdown_20d/60d`
- `price_percentile_20d/60d`
- `rsi_14`
- `remaining_size`
- `pure_bond_value`
- `pure_bond_premium_rate`

后续可以从 `src/cb_qmt_ai/strategy/factors.py` 和 `src/cb_qmt_ai/strategy/library.py` 继续扩展。

## SQLite Schema

项目会把核心数据写入 `data/sqlite/cb_qmt_ai.db`，当前主要表包括：

- `bond_snapshot`
- `bond_daily`
- `stock_daily`
- `strategy_run`
- `strategy_holding`
- `strategy_recommendation`
- `execution_action`

整体缓存策略是：

- 优先从 SQLite 读取历史数据
- 数据缺失时再调用 AKShare 增量补齐
- 首次运行进行全量窗口回填
- 后续运行尽量只做增量更新

## Notes

- 当前版本更偏向研究原型与模拟执行闭环，不是生产级交易系统
- 部分历史字段可能基于当前快照回填，回测结果不应直接视作无偏实盘表现
- QMT 目前接的是模拟适配层，若后续接入真实柜台接口，还需要补足实盘接入细节

## License

暂未声明，默认保留所有权利。如需开源发布，建议补充明确的许可证。
