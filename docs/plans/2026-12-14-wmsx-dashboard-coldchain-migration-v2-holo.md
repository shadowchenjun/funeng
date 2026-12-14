# 迁移方案 v2：Holo 数据源架构（不走 wmsx 鉴权打通）

> 变更记录：v1 计划（Sprint 0-4，funeng 后端反代 wmsx 接口）**作废**。
> 决策（谷龙飞，2026-12-14）：不做任何双方系统鉴权打通；BI 将所需数据源抽取到 Hologres；
> funeng 前端直接读 Holo；非原样迁移，实现功能点；筛选项（仓库等维度）也由 Holo 反向加工提供。
> 配套：`docs/plans/2026-12-14-wmsx-dashboard-inventory.md`（Sprint 0 源码盘点表，仍然有效，作为指标口径依据）

## 1. 新架构

```
wmsx 6个业务库 ──(BI 定时抽取/加工)──▶ Hologres（bi_analysis）
                                          │
funeng backend (FastAPI /api/coldchain/*) ─┤  只读查询 Holo（自有连接，非 CodeOPC MCP）
                                          │
funeng frontend (/cold-chain 5 Tab) ◀─────┘  ECharts 渲染
```

- **funeng 后端职责**：Holo 只读连接 + 查询接口封装（指标聚合、筛选维度下拉、明细），不代理 wmsx。
- **Holo 连接方式**：funeng backend 用**自己的**数据源连接（新增环境变量 `HOLO_DATABASE_URL`，与现有 `DATABASE_URL`/Supabase 并列），不经 CodeOPC 的 holo MCP。funeng 已有 SQLAlchemy 2 + psycopg3，Hologres 兼容 PostgreSQL 协议，仅需在 `backend/app/database.py` 增加第二个只读 engine。
- **注意**：浏览器无法直连 Postgres，"前端读 Holo"实际链路是 前端 → funeng `/api/coldchain/*` → Holo，前端只碰 funeng 接口。
- **鉴权**：仅 funeng 自身登录态（现有 token 路由守卫），与 wmsx 零耦合。
- **筛选项**：仓库/货主/渠道等下拉数据不再调 wmsx-basic，改由 Holo 维度表提供（BI 侧反向加工）。

## 2. 5 个看板的功能点（非原样迁移的落地清单）

### T1 核心 KPI 仪表盘（Tab: kpi-core，默认）
- 指标卡：今日发运单量/订单量、30 天仓库进度、24h 发运作业时长分布、24h 拣货员 Top5、商品缺口(queryGoodsGap)、未下传数(selectNotDownCount)
- 筛选：仓库、货主、日期
- 原页面 1353 行 + 7 接口 → Holo 表聚合后 1 个汇总接口 + 1 个趋势接口可覆盖

### T2 库位热力图（Tab: location-heatmap）
- 三级下钻：库区 → 区域 → 库位；每级展示库存量热力（`staticsInvLocationBy*` 口径）+ 库位拣货频次热力（`queryForHeatMap` 口径）
- 筛选：仓库（+库区联动）
- **写操作（bindLocation 等库位绑定）不迁移**，纯只读分析
- Holo 需要：库位主数据表（库区/区域/库位层级）+ 库存快照表 + 拣货频次统计表

### T3 监控看板（Tab: monitor-kanban）
- 总监控点与高中低风险汇总、按大类/模块/监控项统计、24h 风险趋势、实时预警列表
- 原数据来自 wmsx-monitor 运行态 —— BI 抽取的是**监控结果表**（模块、监控项、风险等级、触发时间、处理状态），实时性取决于抽取频率
- Holo 需要：监控告警明细表（含风险等级、模块、状态、时间）

### T4 拣播校看板（Tab: pick-seed-validate）
- 波次进度（waveProgress）、任务进度（taskProgress）、异常监控（exceptionMonitor）、反拣池（reversePickPool）+ 时钟头部
- Holo 需要：波次任务明细（波次号、类型、任务量、完成量、状态、时间、异常类型）

### T5 加工看板（Tab: process-work）
- 加工计划/任务/拆分任务统计、订单按工序进度、物料/目标品数量、加工员产能、任务趋势（11 接口）
- Holo 需要：加工任务明细表（计划单、任务单、工序、状态、数量、加工员、时间）

### 公共筛选维度（Holo 反向加工）
- `dim_warehouse`（仓库）、`dim_owner`（货主）、`dim_channel`（渠道）——从 wmsx-basic 的 basWarehouse/basOwner/sysCustomerCode 抽取即可，不需要接 wmsx-basic 服务

## 3. 迁移步骤（Sprint 1-4 修订版）

- **S1 骨架**：`frontend/src/views/coldchain/` 五个 Tab 组件 + 容器替换 `/cold-chain`；安装 echarts；echarts 按需封装 `components/charts/`
- **S2 后端数据层**：`backend/` 新增 Holo 只读连接 + `/api/coldchain/*` 接口（metrics + dims）；表结构按 BI 落地表适配
- **S3 逐看板实现**（每看板一个 commit）：T4 → T5 → T1 → T3 → T2（从简到难，T4 先打通前后端链路）
- **S4 收尾**（决策 2026-12-14）：旧 `ColdChain.vue`、旧接口 `/api/cold-chain/*`、`test_cold_chain.py` **全部保留不删**，仅不再挂路由；agent-lint 全绿；灰度切换
- **并行依赖**：BI 抽数任务（见下节清单）与 S1/S2 可并行；**Holo 未就绪期间**，S2 只落接口壳 + 契约模型 + mock，S3 页面用 mock 联调；Holo 落表后替换 DSN 跑真实数据核对

## 4. 给 BI 的数据源需求清单（抽取到 Holo）

> 口径以 wmsx 线上接口为基准（见盘点表），BI 加工成宽表/事实表 + 维度表；建议每日 T+1 增量，监控/拣播校类可 15min~1h 增量。

| # | 目标表（建议） | 粒度 | 关键字段 | 来源 | 支撑看板 |
|---|---|---|---|---|---|
| 1 | dim_warehouse | 仓库 | 仓库ID/编码/名称/状态 | wmsx-basic basWarehouse | 全部 |
| 2 | dim_owner | 货主 | 货主ID/编码/名称 | wmsx-basic basOwner | 全部 |
| 3 | dim_channel | 渠道 | 渠道ID/名称/客户类型 | wmsx-basic sysCustomerCode | T4 |
| 4 | dws_kpi_dashboard_d | 仓库+日 | 发运单量、订单量、作业时长分布、拣货人Top5口径明细 | wmsx-outbound kpiDashboard 4接口口径 | T1 |
| 5 | dws_oms_gap_d | 仓库+日 | 商品缺口数、未下传数 | omsservice 2接口口径 | T1 |
| 6 | dim_location_tree | 库区-区域-库位 | 层级ID/名称/仓库 | wmsx-basic | T2 |
| 7 | dws_inv_location_snap | 库位快照 | 库位、库存量（按天） | wmsx-inventory statics 口径 | T2 |
| 8 | dws_pick_freq_location | 库位+日 | 拣货频次 | wmsx-invmanage queryForHeatMap 口径 | T2 |
| 9 | dwd_monitor_alert | 告警明细 | 模块、监控项、风险等级、触发时间、状态 | wmsx-monitor kanban 4接口口径 | T3 |
| 10 | dwd_wave_task | 波次任务明细 | 波次号、类型、任务量、完成量、状态、异常类型、反拣标记、时间 | wmsx-outbound pickSeedValidateMonitor 4接口口径 | T4 |
| 11 | dwd_process_task | 加工任务明细 | 计划单、任务单、工序、状态、数量、加工员、完成量、时间 | wmsx-invmanage processKanban 11接口口径 | T5 |

## 5. 风险与注意

1. **口径保真**：BI 加工的指标必须与 wmsx 线上接口结果抽样对齐（每看板抽 3 个核心数字核对），避免"看起来像但数不对"。
2. **实时性衰减**：监控看板/拣播校原本近实时，改 Holo 后取决于抽取频率；页面保留自动刷新（间隔 ≥ 抽取周期，如 5min）。
3. **Holo 连接**：funeng backend 需要 Holo 只读账号 + 网络/白名单打通，凭证走 `HOLO_DATABASE_URL` 环境变量；**不要把 Holo 凭证放前端**（延续 v1 安全红线）。
6. **Holo 尚未就绪 → 契约先行**：§4 清单即 funeng 与 BI 之间的**数据契约**（表名/粒度/字段/更新频率）。funeng 侧按契约先定义 Pydantic 响应模型 + SQL 查询层 + 前端页面，用契约形态的 mock 数据开发联调；BI 落表后只需替换 DSN，不改代码。若 BI 最终表结构与契约有出入，以契约变更单同步修改查询层。
7. **契约落表前不开发真实聚合 SQL**：只写接口壳 + mock，避免对着不存在的表猜字段。
4. **功能取舍已定**：热力图库位绑定写操作不迁移；旧冷链 Mock 页整页替换（旧文件/旧接口/旧测试保留）。
5. **Holo MCP 不用于本链路**：funeng 侧不依赖 CodeOPC 的 holo MCP；表结构核对以 BI 提供的 DDL/契约文档为准。
