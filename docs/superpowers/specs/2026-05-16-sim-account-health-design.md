# Sim Account And Strategy Health Design

## Goal

为 `cb-qmt-ai` 增加一套自有模拟交易闭环，不依赖国金或 QMT 影子账号，先让系统自己能够表达：

- 今天策略给出了什么目标持仓
- 模拟账户实际执行了什么动作
- 执行之后账户现金、持仓、总资产如何变化
- 最近一段时间策略的“回测表现”与“模拟账户真实表现”是否出现明显偏差

这套能力的目标不是做成平台，而是做成一套你自己每天能用、能判断策略是否还值得继续跑的交易工作台。

## Scope

本次改造只覆盖个人自用的最小模拟交易闭环。

本次包含：

- 自有模拟账户状态
- 调仓动作生成与成交记录
- 每日账户净值更新
- 策略健康度评估
- 页面展示模拟账户和健康度结果

本次不做：

- 接国金或 QMT 实际模拟账号
- 实时撮合引擎
- 复杂撮合细节
- 分钟级回放
- 多账户支持
- 复杂风控引擎

## Core Principle

必须把以下三层分开：

1. `研究结果`
   回测看到的策略表现
2. `执行结果`
   当天计划动作有没有成功成交
3. `账户结果`
   真实模拟账户净值、现金、持仓怎么变化

系统最终要让你看到的是：

- 策略看起来好不好
- 模拟执行到底有没有跟上
- 模拟账户真实表现是不是已经明显变差

## Recommended Approach

采用“轻量日频模拟账户”的方式实现：

- 每个交易日只在策略运行时处理一次调仓
- 使用当天选出的目标持仓与当前模拟账户持仓做差分
- 生成卖出、买入动作
- 以简化成交规则更新持仓和现金
- 根据收盘价更新账户总资产与净值

选择这个方案的原因：

- 符合你当前日频策略系统的结构
- 足够表达“策略是否有效”
- 不会把系统过早拖进复杂交易引擎实现

## Execution Model

### 1. 目标持仓

每天策略运行后，会得到一组目标持仓：

- `bond_symbol`
- `target_weight`
- `price`
- `strategy_id`

这仍然沿用现在的推荐逻辑。

### 2. 当前账户状态

模拟账户需要维护：

- 当前现金
- 当前持仓列表
- 每只持仓数量
- 每只持仓成本
- 当前总资产
- 当前净值

### 3. 调仓差分

每天根据：

- 当前账户持仓
- 当天目标持仓

生成三类动作：

- `sell`：当前持有但目标里已不需要，或目标权重下降
- `buy`：目标需要但当前不足
- `hold`：目标和当前基本一致

### 4. 简化成交规则

本次模拟不做复杂订单簿撮合，只做轻量成交规则：

- 默认使用当日参考价成交
- 如果现金不足，买单部分失败或缩量
- 卖单只要有持仓且数量足够，则成交
- 不支持部分成交队列模型

也就是说，这一版重点是“执行闭环”，不是“高精度撮合”。

## Database Design

在现有 SQLite 基础上新增 4 张表。

### 1. `sim_account`

用途：保存模拟账户每日汇总状态。

关键字段：

- `run_date` `TEXT NOT NULL`
- `account_id` `TEXT NOT NULL`
- `cash` `REAL NOT NULL`
- `market_value` `REAL NOT NULL`
- `total_asset` `REAL NOT NULL`
- `nav` `REAL NOT NULL`
- `daily_pnl` `REAL`
- `daily_return` `REAL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(run_date, account_id)`

说明：

- 初始只有一个默认账户，例如 `default_sim`
- `nav` 以初始资金为 1.0 基准计算

### 2. `sim_position`

用途：保存模拟账户每日持仓快照。

关键字段：

- `run_date` `TEXT NOT NULL`
- `account_id` `TEXT NOT NULL`
- `bond_symbol` `TEXT NOT NULL`
- `bond_name` `TEXT`
- `quantity` `INTEGER NOT NULL`
- `avg_cost` `REAL NOT NULL`
- `close_price` `REAL NOT NULL`
- `market_value` `REAL NOT NULL`
- `unrealized_pnl` `REAL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(run_date, account_id, bond_symbol)`

### 3. `sim_trade`

用途：保存模拟成交记录。

关键字段：

- `trade_id` `TEXT NOT NULL`
- `run_date` `TEXT NOT NULL`
- `account_id` `TEXT NOT NULL`
- `strategy_id` `TEXT`
- `bond_symbol` `TEXT NOT NULL`
- `side` `TEXT NOT NULL`
- `price` `REAL NOT NULL`
- `quantity` `INTEGER NOT NULL`
- `amount` `REAL NOT NULL`
- `status` `TEXT NOT NULL`
- `message` `TEXT`
- `created_at` `TEXT NOT NULL`

约束：

- 主键：`trade_id`

说明：

- `status` 取值可为：`filled`, `rejected`, `skipped`
- 这张表和 `execution_action` 不是同一层
- `execution_action` 是动作意图；`sim_trade` 是模拟成交结果

### 4. `strategy_health`

用途：保存每天每个策略的健康度评估。

关键字段：

- `run_date` `TEXT NOT NULL`
- `strategy_id` `TEXT NOT NULL`
- `strategy_name` `TEXT NOT NULL`
- `recent_20d_backtest_return` `REAL`
- `recent_20d_sim_return` `REAL`
- `return_gap` `REAL`
- `recent_20d_execution_fill_rate` `REAL`
- `recent_20d_max_drawdown` `REAL`
- `health_status` `TEXT NOT NULL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(run_date, strategy_id)`

## Sim Account Rules

### Initial State

默认模拟账户：

- `account_id = default_sim`
- 初始资金使用当前配置 `initial_cash`
- 初始无持仓
- 初始 `nav = 1.0`

### Daily Execution Order

每天运行时按这个顺序：

1. 读取上一交易日模拟账户状态
2. 读取今天主推荐策略的目标持仓
3. 生成调仓动作
4. 先卖后买
5. 更新当日持仓和现金
6. 计算当日总资产和净值
7. 写入 `sim_account`、`sim_position`、`sim_trade`
8. 基于最近窗口更新 `strategy_health`

### Cost And PnL

本次最小实现：

- 不引入复杂手续费模型，默认可先设为 0
- 账户收益由持仓市值变化和现金共同决定
- 持仓成本使用加权平均成本

后续如果需要，可以再补简单手续费和滑点模型。

## Health Evaluation Rules

策略健康度重点解决这个问题：

- 回测很好看，但模拟账户最近真实表现已经变差了吗？

建议计算：

- 最近 20 个交易日回测收益
- 最近 20 个交易日模拟账户收益
- 两者差值 `return_gap`
- 最近 20 个交易日执行成功率
- 最近 20 个交易日模拟账户最大回撤

并给出简单状态：

- `正常`
  模拟收益没有明显偏离回测，成交成功率正常
- `观察`
  模拟收益明显跑输回测，或成交成功率偏低
- `暂停`
  连续表现很差，或回撤与偏差超过阈值

初始阈值可以简单设置，后续再调。

## Workflow Integration

现有工作流调整为：

1. 先完成数据更新与策略计算
2. 生成主推荐策略目标持仓
3. 调用模拟账户执行器处理调仓
4. 写入模拟账户相关结果
5. 更新策略健康度
6. 继续输出现有 CSV、SQLite、浏览页数据

也就是说，当前工作流从：

- “生成委托建议”

变成：

- “生成建议 + 真实模拟执行 + 更新账户状态”

## Web Browser Changes

数据库浏览页增加 3 个业务区块：

### 1. 模拟账户摘要

展示：

- 现金
- 持仓市值
- 总资产
- 当前净值
- 当日收益
- 当日收益率

### 2. 模拟持仓

展示当天模拟账户持仓：

- 转债代码
- 转债名称
- 持仓数量
- 持仓成本
- 最新价格
- 市值
- 浮盈亏

### 3. 策略健康度

展示当天各策略健康状态：

- 策略名
- 最近 20 天回测收益
- 最近 20 天模拟收益
- 偏差
- 执行成功率
- 最近 20 天最大回撤
- 状态

这样你每天打开页面，就能看到：

- 策略结果
- 模拟交易结果
- 账户状态
- 策略最近是不是该警惕

## Minimal Broker Refactor

当前 `MockQmtBroker` 太弱，只记录订单和现金变化。

这次建议：

- 不继续扩这个名字语义不清的类
- 新增更明确的本地模拟执行器，例如：
  - `SimAccountEngine`
  - `SimAccountState`
  - `SimTradeResult`

它们负责：

- 持仓快照读写
- 调仓差分
- 模拟成交
- 账户净值更新

## Error Handling

需要处理：

- 第一天无历史账户状态：自动初始化
- 今日无目标持仓：允许只持有现金
- 现金不足：买单缩量或失败，并写明原因
- 卖出数量不足：拒绝成交并记录
- 某日价格缺失：跳过该标的并标记异常

## Testing

至少覆盖：

1. 首次运行时能初始化模拟账户
2. 有目标持仓时能生成买入成交
3. 有旧持仓时能生成卖出成交
4. 现金不足时能正确拒绝或缩量
5. 模拟账户净值能按持仓和现金更新
6. `strategy_health` 能正确写入
7. 浏览页能显示模拟账户和健康度
8. 连续两天运行时能继承上一日账户状态

## Success Criteria

完成后，这套系统应该能回答下面几个问题：

- 今天策略推荐了什么？
- 模拟账户今天实际买卖了什么？
- 模拟账户现在还剩多少钱、持有什么？
- 过去一段时间真实模拟结果和回测差了多少？
- 这个策略现在是正常、观察还是暂停？

如果能稳定回答这些问题，这套系统就已经从“研究原型”升级为“你自己可持续使用的交易工作台”。
