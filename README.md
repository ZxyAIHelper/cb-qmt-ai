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

## 当前实现说明

- 当前版本是日频研究和模拟执行闭环
- 回测默认使用 3 年历史窗口，按天滚动重建候选池并生成等权组合收益
- 当前因子注册表包含：
  `double_low`、`price_to_conversion`、`listing_age_days`、`bond_momentum_5d/10d/20d/60d`、`stock_momentum_5d/10d/20d/60d`、`volatility_5d/20d/60d`、`avg_volume_5d/20d/60d`、`max_drawdown_20d/60d`、`price_percentile_20d/60d`、`rsi_14`、`remaining_size`、`pure_bond_value`、`pure_bond_premium_rate`
- 因子是注册表驱动的，入口在 `src/cb_qmt_ai/strategy/factors.py`，后面可以继续按同样方式扩充
- QMT 目前通过 `QmtSimulationBroker` 走模拟适配层；如果你后续提供真实 QMT Python 接口位置，可以继续替换成真正的模拟柜台接入
- 当前公开数据方案仍然存在现实限制：部分静态字段使用当前快照回填到历史回测，适合作为研究原型，不应直接视作无偏实盘级回测
