# Database Browser Design

## Goal

为 `cb-qmt-ai` 增加一个面向业务的本地数据查看页面，直接从 SQLite 读取内容，而不是依赖导出的 CSV 或静态 HTML 结果快照。

页面的目标是让你能方便查看：

- 某一天的策略结果
- 某一天每个策略的持仓
- 某一天的执行记录
- 数据库当前的数据覆盖情况

这个页面服务于“自己日常查看”，所以优先保证：

- 简单
- 直接
- 可切换日期
- 数据来自数据库当前内容

## Scope

本次页面只覆盖 SQLite 中已经落库的业务结果，不做复杂 BI 系统。

本次包含：

- 本地小服务
- 一个简单单页页面
- 按日期切换查看结果
- 查看策略结果、持仓、执行记录、数据概览

本次不做：

- 登录权限
- 多用户访问
- 图表系统
- 复杂筛选器
- 自定义 SQL 查询器
- 可编辑数据库内容

## Recommended Approach

采用一个本地轻量服务，直接读取 SQLite：

- 服务启动后监听本地端口
- 浏览器访问本地 URL
- 页面通过接口读取数据库内容
- 切换日期时重新请求对应日期数据

选择这个方案的原因：

- 它是真正“展示数据库当前内容”，不是导出快照
- 结构比静态页面多一层服务，但仍然足够轻
- 后面如果你想再加“按策略筛选”或“查某只债”，很容易扩展

## User Experience

页面保持单页结构，尽量简单。

从上到下只有 5 个区块：

### 1. 日期切换

页面顶部提供一个日期下拉框。

功能：

- 默认显示数据库里最新一个 `run_date`
- 支持切换到历史日期
- 切换后刷新整页业务数据

日期候选来源：

- `strategy_run.run_date`
- 如果需要，也可以兼容 `strategy_recommendation.run_date`

### 2. 运行摘要

显示当前日期的一组摘要信息：

- 当前查看日期
- 是否存在推荐策略
- 当前主推荐策略
- 推荐策略数量
- 当天执行动作数量
- 数据库最近更新时间

这块是页面的“抬头信息”，让你一眼知道今天跑了什么。

### 3. 策略结果

表格展示当天所有策略的主要指标：

- `strategy_name`
- `strategy_id`
- `recommendation_score`
- `annualized_return`
- `max_drawdown`
- `annualized_volatility`
- `sharpe_ratio`
- `recent_3m_return`
- `recent_6m_return`
- `selected_count`

要求：

- 默认按 `recommendation_score` 降序
- 如果某个字段为空，允许留空，不做额外降级提示

### 4. 策略持仓

展示当天推荐策略的持仓明细。

交互：

- 页面内提供一个策略下拉框
- 默认选中当天排名第一的推荐策略
- 切换策略后刷新持仓表

字段：

- `bond_symbol`
- `bond_name`
- `target_weight`
- `price`
- `score`

### 5. 执行记录

展示当天执行动作。

字段：

- `strategy_id`
- `bond_symbol`
- `action_type`
- `side`
- `price`
- `quantity`
- `status`
- `message`
- `created_at`

这一块主要用来核对“今天到底下了什么动作”。

### 6. 数据概览

只放少量数据库统计，不展示原始表明细。

字段建议：

- `bond_snapshot` 总行数
- `bond_daily` 总行数
- `stock_daily` 总行数
- `strategy_run` 总行数
- `execution_action` 总行数
- `bond_daily` 最新交易日
- `stock_daily` 最新交易日
- `bond_snapshot` 最新快照日

这块是为了让你确认数据库大概有没有持续更新，不是做技术后台。

## Backend Design

新增一个很轻的本地 Web 服务模块。

推荐结构：

- `src/cb_qmt_ai/web/app.py`
  页面服务入口
- `src/cb_qmt_ai/web/db_queries.py`
  所有 SQLite 查询逻辑
- `src/cb_qmt_ai/web/templates/`
  如果使用模板文件，可放这里；如果用内嵌 HTML，也可以只保留 Python 生成
- `src/cb_qmt_ai/web/static/`
  少量 CSS/JS，如果需要

服务职责：

- 提供一个 HTML 页面
- 提供几个只读 JSON 接口
- 从 SQLite 查询对应日期数据

不负责：

- 写数据库
- 跑策略
- 做任何后台任务调度

## API Design

建议只做最小接口集。

### `GET /`

返回主页面 HTML。

### `GET /api/dates`

返回可选日期列表。

返回示例：

```json
{
  "dates": ["2026-05-15", "2026-05-14", "2026-05-13"],
  "latest": "2026-05-15"
}
```

### `GET /api/overview?date=YYYY-MM-DD`

返回页面摘要与数据概览。

返回示例：

```json
{
  "run_date": "2026-05-15",
  "top_strategy_id": "baseline_multi_factor",
  "top_strategy_name": "Baseline Multi-Factor",
  "recommendation_count": 3,
  "execution_count": 5,
  "db_stats": {
    "bond_snapshot_rows": 340,
    "bond_daily_rows": 9718,
    "stock_daily_rows": 14594,
    "strategy_run_rows": 3,
    "execution_action_rows": 5,
    "latest_bond_trade_date": "2026-05-15",
    "latest_stock_trade_date": "2026-05-15",
    "latest_snapshot_date": "2026-05-15"
  }
}
```

### `GET /api/strategies?date=YYYY-MM-DD`

返回当天策略结果表。

### `GET /api/holdings?date=YYYY-MM-DD&strategy_id=...`

返回当天某个策略的持仓。

### `GET /api/executions?date=YYYY-MM-DD`

返回当天执行动作。

## Query Rules

查询数据时的规则：

- 策略结果来自 `strategy_run`
- 推荐顺序优先来自 `strategy_recommendation`
- 持仓来自 `strategy_holding`
- 执行动作来自 `execution_action`
- 数据概览来自各表的聚合查询

如果当天没有某类数据：

- 页面正常展示空表
- 不抛异常页面崩溃
- 用简单空状态提示，如 `No holdings available`

## Frontend Design

页面保持非常轻：

- 不引入 React、Vite 等前端工程
- 用服务端输出一个简单 HTML 页面
- 用少量原生 JS 调接口、切换日期和策略

交互仅保留：

- 切换日期
- 切换策略查看持仓

不做：

- 图表
- 排行拖拽
- 复杂排序筛选
- 客户端缓存系统

## Data Freshness

页面显示的是数据库当前内容。

这意味着：

- 如果你先跑工作流，再打开页面，就能看到最新结果
- 如果你再次跑工作流，再刷新页面，就能看到新数据
- 页面本身不负责触发策略运行

## CLI Entry

建议提供一个本地启动命令，例如：

```bash
PYTHONPATH=src python -m cb_qmt_ai.web.app
```

默认行为：

- 读取 `data/sqlite/cb_qmt_ai.db`
- 启动本地服务，例如 `http://127.0.0.1:8000`
- 控制台打印访问地址

## Error Handling

需要处理的情况：

- 数据库文件不存在：页面返回清晰提示，告诉用户先跑工作流
- 某些表为空：页面显示空状态，不报错
- 日期不存在：返回空结果
- 查询异常：返回简洁错误，不暴露复杂堆栈给页面

## Testing

至少需要覆盖：

1. 服务能成功启动
2. `/api/dates` 能返回日期列表
3. `/api/overview` 能返回摘要和数据库统计
4. `/api/strategies` 能返回当天策略数据
5. `/api/holdings` 能按 `strategy_id` 返回持仓
6. `/api/executions` 能返回当天执行记录
7. 数据库为空时页面和接口能正常返回空结果

## Success Criteria

满足以下条件即视为完成：

- 页面不是看 CSV，而是直接看 SQLite 当前内容
- 可以切换历史日期
- 可以查看当天策略结果、持仓、执行记录
- 可以看到数据库基础统计信息
- 页面和交互足够简单，适合日常自己查看
