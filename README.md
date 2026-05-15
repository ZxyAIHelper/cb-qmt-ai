# cb-qmt-ai

可转债日频数据获取、回测和 QMT 模拟交易项目。

## 功能

- 用 AKShare 获取可转债和正股日频数据
- 构建双低增强轮动候选池
- 自动运行 3 年日频滚动回测
- 通过 QMT 模拟适配器执行信号
- 在 AKShare 单接口失败时自动回退到内置样例数据，保证流程可跑通

## 开发

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest tests -v
PYTHONPATH=src python -m cb_qmt_ai.cli
```

## 输出目录

- `data/raw/`：原始市场快照
- `data/processed/`：候选池和选中标的
- `data/signals/`：信号和模拟委托
- `data/reports/`：回测净值曲线
- `data/sqlite/`：SQLite 主数据源和运行结果库

## Strategy Library Outputs

- `data/reports/strategy_metrics.csv`：所有已配置策略的统一评估指标
- `data/reports/strategy_recommendations.csv`：按稳健推荐分排序后的推荐策略
- `data/reports/recommended_strategy_holdings.csv`：推荐策略当前持仓
- `data/reports/report.html`：静态可视化报告页
- `data/signals/latest_signals.csv`：当前主推荐策略的最新信号
- `data/processed/selected.csv`：当前主推荐策略的最新选中标的
- `data/signals/orders.csv`：当前主推荐策略的模拟委托
- `data/reports/equity_curve.csv`：当前主推荐策略的净值曲线

## SQLite Cache

项目现在会把市场数据和策略结果写入 `data/sqlite/cb_qmt_ai.db`。

- `bond_snapshot`：每日可转债全市场快照
- `bond_daily`：可转债日线历史
- `stock_daily`：正股日线历史
- `strategy_run`：每次运行的策略指标结果
- `strategy_holding`：每次运行的推荐策略持仓
- `strategy_recommendation`：每日最终推荐策略排名
- `execution_action`：模拟执行或后续实盘执行记录

运行逻辑是：

- 优先从 SQLite 读取历史数据
- 缺历史时再向 AKShare 补数
- 首次抓取走全量窗口
- 后续运行只做增量更新
- CSV 和 HTML 输出继续保留，作为查看和兼容层

## Database Browser

启动本地数据库浏览页：

```bash
PYTHONPATH=src python -m cb_qmt_ai.web.app
```

然后打开 `http://127.0.0.1:8000`，就可以直接查看 SQLite 里的：

- 按 `run_date` 切换的策略结果
- 某个策略当天持仓
- 当天执行动作
- 数据库当前统计信息

## 当前实现说明

- 当前版本是日频研究、多策略比较和模拟执行闭环
- 回测默认使用 3 年历史窗口，按天滚动重建候选池并生成等权组合收益
- 当前会运行一组固定策略，并输出统一指标、推荐排序和主推荐策略的执行结果
- 当前因子注册表包含：
  `double_low`、`price_to_conversion`、`listing_age_days`、`bond_momentum_5d/10d/20d/60d`、`stock_momentum_5d/10d/20d/60d`、`volatility_5d/20d/60d`、`avg_volume_5d/20d/60d`、`max_drawdown_20d/60d`、`price_percentile_20d/60d`、`rsi_14`、`remaining_size`、`pure_bond_value`、`pure_bond_premium_rate`
- 因子是注册表驱动的，入口在 `src/cb_qmt_ai/strategy/factors.py`，后面可以继续按同样方式扩充
- QMT 目前通过 `QmtSimulationBroker` 走模拟适配层；如果你后续提供真实 QMT Python 接口位置，可以继续替换成真正的模拟柜台接入
- 当前公开数据方案仍然存在现实限制：部分静态字段使用当前快照回填到历史回测，适合作为研究原型，不应直接视作无偏实盘级回测
