# SQLite Market Data Design

## Goal

为 `cb-qmt-ai` 引入一个以 SQLite 为主的数据层，支持：

- 首次全量抓取历史数据
- 后续每日增量更新历史数据
- 每日快照按日期留档
- 策略运行优先从 SQLite 读取历史数据
- 多策略结果和推荐结果落库
- 预留执行动作记录，支持后续 QMT 或模拟执行回写

本设计的目标不是做一个通用量化数据库，而是把当前项目从“每次全量拉取 + 只写 CSV 结果”升级为“本地持久化 + 增量维护 + 可复盘”。

## Scope

本次改造覆盖三层数据：

1. 市场数据层：转债日线、正股日线、每日转债快照
2. 策略结果层：每次运行的策略指标、持仓、推荐结果
3. 执行记录层：买卖动作及执行状态

本次不做：

- 引入外部数据库服务
- 改造成分布式数据平台
- 接入真实 QMT 下单
- 历史回测结果全量逐日落库到独立大表

## Architecture

SQLite 将成为本项目的主历史数据源。

每日工作流的核心顺序调整为：

1. 抓取当天全市场转债快照并写入 SQLite
2. 根据快照筛出需要维护的转债和正股标的
3. 查询 SQLite 中已有的历史数据范围
4. 对缺失标的执行首次全量抓取
5. 对已有标的只做增量抓取
6. 策略回测和选股从 SQLite 中读取历史数据
7. 将策略结果写回 SQLite
8. 继续保留现有 CSV/HTML 输出，作为报告和兼容层

原则上，AKShare 只负责“补数”，不再作为每次策略运行的主历史来源。

## Database Location

数据库文件路径固定为：

- `data/sqlite/cb_qmt_ai.db`

该文件由应用自动创建。

## Table Design

### 1. `bond_daily`

用途：保存可转债逐日历史行情。

关键字段：

- `bond_symbol` `TEXT NOT NULL`
- `trade_date` `TEXT NOT NULL`
- `open` `REAL`
- `high` `REAL`
- `low` `REAL`
- `close` `REAL`
- `volume` `REAL`
- `source` `TEXT NOT NULL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(bond_symbol, trade_date)`

索引：

- `idx_bond_daily_trade_date(trade_date)`

说明：

- `trade_date` 使用 `YYYY-MM-DD`
- 同一标的同一天只保留一条记录
- 重复运行使用 upsert 覆盖当日同键记录

### 2. `stock_daily`

用途：保存正股逐日历史行情。

关键字段：

- `stock_symbol` `TEXT NOT NULL`
- `trade_date` `TEXT NOT NULL`
- `open` `REAL`
- `high` `REAL`
- `low` `REAL`
- `close` `REAL`
- `volume` `REAL`
- `source` `TEXT NOT NULL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(stock_symbol, trade_date)`

索引：

- `idx_stock_daily_trade_date(trade_date)`

### 3. `bond_snapshot`

用途：保存每日全市场可转债快照。

关键字段：

- `snapshot_date` `TEXT NOT NULL`
- `bond_symbol` `TEXT NOT NULL`
- `spot_symbol` `TEXT`
- `bond_name` `TEXT`
- `stock_symbol` `TEXT`
- `cb_close` `REAL`
- `convert_premium_rate` `REAL`
- `transfer_value` `REAL`
- `transfer_price` `REAL`
- `amount` `REAL`
- `redeem_status` `TEXT`
- `redeem_count` `TEXT`
- `remaining_size` `REAL`
- `listing_date` `TEXT`
- `source` `TEXT NOT NULL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(snapshot_date, bond_symbol)`

索引：

- `idx_bond_snapshot_bond_symbol(bond_symbol)`
- `idx_bond_snapshot_stock_symbol(stock_symbol)`

说明：

- 快照是“按天累积”，不是覆盖前一天
- 同一天重复跑允许 upsert 覆盖

### 4. `workflow_run`

用途：记录每次工作流的运行情况，便于排障和审计。

关键字段：

- `run_id` `TEXT NOT NULL`
- `run_date` `TEXT NOT NULL`
- `started_at` `TEXT NOT NULL`
- `finished_at` `TEXT`
- `status` `TEXT NOT NULL`
- `source` `TEXT`
- `snapshot_rows` `INTEGER`
- `bond_symbols_maintained` `INTEGER`
- `stock_symbols_maintained` `INTEGER`
- `bond_daily_rows_inserted` `INTEGER`
- `stock_daily_rows_inserted` `INTEGER`
- `error_message` `TEXT`

约束：

- 主键：`run_id`

说明：

- `run_id` 使用工作流内生成的唯一 ID
- 一次运行失败也应写记录

### 5. `strategy_run`

用途：保存某次运行中每个策略的总体表现。

关键字段：

- `run_date` `TEXT NOT NULL`
- `strategy_id` `TEXT NOT NULL`
- `strategy_name` `TEXT NOT NULL`
- `style_tag` `TEXT NOT NULL`
- `recommendation_score` `REAL`
- `annualized_return` `REAL`
- `max_drawdown` `REAL`
- `annualized_volatility` `REAL`
- `sharpe_ratio` `REAL`
- `recent_3m_return` `REAL`
- `recent_6m_return` `REAL`
- `selected_count` `INTEGER`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(run_date, strategy_id)`

### 6. `strategy_holding`

用途：保存某次运行里每个策略当天的持仓明细。

关键字段：

- `run_date` `TEXT NOT NULL`
- `strategy_id` `TEXT NOT NULL`
- `bond_symbol` `TEXT NOT NULL`
- `bond_name` `TEXT`
- `target_weight` `REAL`
- `price` `REAL`
- `score` `REAL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(run_date, strategy_id, bond_symbol)`

### 7. `strategy_recommendation`

用途：保存当天最终推荐给用户的前几名策略。

关键字段：

- `run_date` `TEXT NOT NULL`
- `rank_no` `INTEGER NOT NULL`
- `strategy_id` `TEXT NOT NULL`
- `strategy_name` `TEXT NOT NULL`
- `recommendation_score` `REAL`
- `updated_at` `TEXT NOT NULL`

约束：

- 主键或唯一键：`(run_date, rank_no)`

### 8. `execution_action`

用途：记录模拟执行或实盘执行动作。

关键字段：

- `run_date` `TEXT NOT NULL`
- `strategy_id` `TEXT`
- `bond_symbol` `TEXT NOT NULL`
- `action_type` `TEXT NOT NULL`
- `side` `TEXT NOT NULL`
- `price` `REAL`
- `quantity` `INTEGER`
- `status` `TEXT NOT NULL`
- `broker_order_id` `TEXT`
- `message` `TEXT`
- `created_at` `TEXT NOT NULL`

说明：

- `action_type` 例如：`rebalance`, `entry`, `exit`
- `status` 例如：`pending`, `submitted`, `filled`, `failed`, `cancelled`
- 该表为后续 QMT 接入预留，不要求当前版本立即接满所有字段

## Incremental Update Rules

### Snapshot

每天运行时：

- 总是重新拉取当天全市场快照
- 将结果写入 `bond_snapshot`
- 使用 `(snapshot_date, bond_symbol)` upsert

这保证：

- 每天都有完整截面
- 同一天重复运行不会生成重复记录

### Bond Daily History

对每只需要维护的转债：

1. 查询 `bond_daily` 中该 `bond_symbol` 的最大 `trade_date`
2. 如果没有历史：
   - 拉取近 `backtest_years * 252 + warmup_days + 1` 个交易日数据
   - 全量写入 `bond_daily`
3. 如果已有历史：
   - 仅拉取“最新已有日期之后”的数据
   - 若数据源不支持精确起始过滤，则允许拉取一个较短回补窗口，再按主键 upsert
4. 如果该债当天新进入快照但历史库为空：
   - 视为首次全量抓取

### Stock Daily History

规则与 `bond_daily` 相同，但按 `stock_symbol` 维护。

### Missing Data Tolerance

对于增量更新，允许以下保护性策略：

- 为避免节假日或数据源晚到问题，可额外回补最近 `3-5` 个交易日
- 最终依赖主键 upsert 去重
- 对于单只标的抓取失败，不应中断整批工作流；失败信息写入 `workflow_run` 或运行日志

## Primary Read Path

策略运行时的历史数据读取顺序固定为：

1. 先从 SQLite 查询所需标的历史数据
2. 如果某标的数据不存在或长度不足：
   - 触发补数逻辑
   - 写回 SQLite
   - 再从 SQLite 重新读取
3. 再进入因子计算和策略回测

这意味着：

- SQLite 是主数据源
- AKShare 是补数数据源
- 不再直接把 AKShare 返回结果作为主要历史输入传给策略层

## Integration With Existing Workflow

现有工作流保留整体输出结构，但数据流调整如下：

- `build_candidate_bundle()` 仍负责构造当天快照和候选池
- 新增 SQLite 数据访问层，负责：
  - 初始化 schema
  - 写入快照
  - 查询历史最新日期
  - 批量 upsert 日线数据
  - 批量读取所需历史数据
- `run_daily_workflow()` 改为：
  - 先写快照到 SQLite
  - 再基于候选池做历史补数
  - 再从 SQLite 读取历史数据构建 `histories` / `stock_histories`
  - 然后沿用当前策略、回测、报告逻辑
- 当前 CSV 输出继续保留：
  - `selected.csv`
  - `orders.csv`
  - `equity_curve.csv`
  - `strategy_metrics.csv`
  - `strategy_recommendations.csv`
  - `recommended_strategy_holdings.csv`
  - `report.html`

## Idempotency

重复运行同一天任务时，应满足：

- 不产生重复快照记录
- 不产生重复历史日线记录
- 不产生重复策略运行记录
- 不产生重复推荐结果
- 执行动作记录允许按业务规则单独定义是否去重

实现手段：

- 所有核心表都有明确唯一键
- 写入统一采用 SQLite upsert

## Error Handling

必须处理以下情况：

- SQLite 文件不存在：自动创建
- schema 不存在：自动建表
- 单只标的历史抓取失败：记录错误，继续其他标的
- 快照成功但部分历史失败：工作流可继续，但应写出诊断信息
- 数据不足：策略层按已有逻辑允许空结果或降级结果

## Testing

至少需要覆盖以下测试：

1. schema 初始化能成功创建所有表
2. 快照写入支持同日 upsert
3. 转债历史首次全量写入成功
4. 转债历史增量写入只新增缺失日期
5. 正股历史增量逻辑与转债一致
6. 缺历史时优先补数，再从 SQLite 读取
7. 多策略结果能正确落库
8. 推荐结果能正确落库
9. 执行动作记录能成功写库
10. 重复运行不会制造重复数据

## Migration Strategy

该改造分两步上线：

### Phase 1

- 引入 SQLite 仓储层与 schema
- 市场数据落库
- 历史数据改为优先从 SQLite 读取
- 策略结果写库
- 继续保留现有 CSV 输出

### Phase 2

- 将更多查询和报告直接改为从 SQLite 读取
- 根据后续 QMT 接入情况补全 `execution_action` 的真实字段和状态机

## Non-Goals

本次不做：

- 实时分钟级别行情库
- 全市场全历史完整归档
- 多用户并发写入支持
- 跨机器共享数据库
- 复杂 SQL 分析报表系统

## Success Criteria

满足以下条件即视为成功：

- 第二天运行时不再对已有标的重拉整段 3 年历史
- 历史数据优先从 SQLite 读取
- 缺数据时能自动补数并回写 SQLite
- 每日快照、策略结果、推荐结果、执行动作都有持久化记录
- 现有策略输出和报告功能继续可用
