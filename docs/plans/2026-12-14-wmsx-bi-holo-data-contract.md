# WMSX 看板 → funeng 冷链物流模块：Hologres 数据契约（发给 BI）

| 项 | 内容 |
|---|---|
| 发起方 | 谷龙飞（funeng 冷链物流模块迁移，CodeOPC issue DP-1189） |
| 接收方 | BI 数据团队 |
| 版本 | v1.0（2026-12-14） |
| 目标 | BI 按本文档将 wmsx 数据抽取/加工到 Hologres，funeng 只读消费 |
| 原则 | **不做 wmsx 与 funeng 的鉴权打通**；funeng 不访问 wmsx 任何接口，数据只来自 Holo |
| 变更 | 表名/字段/口径如需调整，请在本文档「变更记录」登记并同步 funeng 侧（联系人：谷龙飞） |

---

## 1. 总体说明

### 1.1 分层约定

| 层 | 前缀 | 谁加工 | 说明 |
|---|---|---|---|
| ODS 镜像层 | `ods_wmsx.` / `ods_oms.` | BI 抽取 | 源表**按主键原样同步**（字段可裁剪，但本文档列出的字段必须保留），不做业务聚合 |
| DWS 汇总层 | `dws_wmsx.` | BI 加工 | 仅 2 张（OMS 缺口/未下传、库存快照），因源在 omsservice / 跨库，由 BI 按口径加工 |

> 为什么以 ODS 为主：wmsx 35 个看板接口的聚合逻辑都在 SQL 里，funeng 后端直接复用这些 SQL 逻辑在 Holo 上聚合，**口径零偏差**；BI 不需要重实现业务口径。

### 1.2 库/Schema

- 建议Schema：`ods_wmsx`（wmsx 各微服务库）、`ods_oms`（omsservice）、`dws_wmsx`（BI 加工汇总）
- Hologres 行存/列存：全部**列存表**，按 `warehouse_id` 分布；日增量表按日期分区（可选）
- 字符集 utf8，时间统一 `timestamptz`（东八区写入）

### 1.3 更新频率

| 组 | 表 | 频率 |
|---|---|---|
| 维度 | 仓库/货主/渠道/库区/库房/库位 | 每日全量（凌晨 02:00 前） |
| 出库作业 | ship_order / item / exception / intercept / wave / wave_opt / task_header / task_detail | **5~15 分钟增量**（拣播校、仪表盘需近实时） |
| 加工 | process_plan / task / target / raw / operation / operation_item | 15~30 分钟增量 |
| 库存 | 库存快照（DWS） | 每小时（热力图） |
| 拣货频次 | inv_location_pick_frequency_day | 每日（T+1） |
| 监控 | monitor_alert | 5 分钟增量（监控看板近实时） |
| OMS | oms_pending / shortage_top10（DWS） | 15~30 分钟 |

### 1.4 通用约定

- 所有表保留源表 `is_delete`、`create_time`、`update_time`，funeng 查询时统一过滤 `is_delete = 0`
- 逻辑删除、状态码等**不翻译**，funeng 侧按 wmsx 枚举翻译（枚举见 §4）
- `biz_date`：出库作业单的业务日期 = `expect_work_time::date`（wmsx 口径），由 funeng 计算亦可，BI 不必落列

---

## 2. 表清单与关系（ER）

```mermaid
title="WMSX 看板 Holo 数据契约 ER"
erDiagram
    ods_bas_warehouse ||--o{ ods_doc_oub_ship_order : warehouse_id
    ods_bas_owner ||--o{ ods_doc_oub_ship_order : owner_id
    ods_doc_oub_wave ||--o{ ods_doc_oub_ship_order : wave_id
    ods_doc_oub_wave ||--o{ ods_doc_oub_wave_opt : wave_id
    ods_doc_oub_ship_order ||--o{ ods_doc_oub_ship_order_item : ship_order_id
    ods_doc_oub_ship_order ||--o{ ods_doc_oub_ship_order_exception : ship_order_id
    ods_doc_oub_ship_order ||--o{ ods_doc_oub_ship_order_intercept : ship_order_id
    ods_wms_task_header ||--o{ ods_wms_task_detail : task_id
    ods_doc_inv_process_plan ||--o{ ods_doc_inv_process_task : plan_id
    ods_doc_inv_process_task ||--o{ ods_doc_inv_process_task_target : task_id
    ods_doc_inv_process_task ||--o{ ods_doc_inv_process_task_raw : task_id
    ods_doc_inv_process_task ||--o{ ods_doc_inv_process_operation : task_id
    ods_doc_inv_process_operation ||--o{ ods_doc_inv_process_operation_item : operation_id
    ods_bas_warehouse ||--o{ ods_bas_stock_region : warehouse_id
    ods_bas_stock_region ||--o{ ods_bas_stock_area : region_id
    ods_bas_stock_area ||--o{ ods_bas_stock_location : area_id
    ods_bas_stock_location ||--o{ ods_inv_location_pick_frequency_day : location_id
    ods_bas_stock_location ||--o{ dws_inv_location_stock_snap : location_id
    ods_bas_warehouse ||--o{ ods_monitor_alert : warehouse_id
```

| # | 表 | 来源库.表 | 支撑看板 |
|---|---|---|---|
| D1 | ods_bas_warehouse | wmsx-basic.bas_warehouse | 全部 |
| D2 | ods_bas_owner | wmsx-basic.bas_owner | 全部 |
| D3 | ods_bas_customer_code | wmsx-basic.sys_customer_code | 拣播校（渠道筛选） |
| D4 | ods_bas_stock_region | wmsx-basic.bas_stock_region | 热力图 |
| D5 | ods_bas_stock_area | wmsx-basic.bas_stock_area | 热力图 |
| D6 | ods_bas_stock_location | wmsx-basic.bas_stock_location | 热力图 |
| F1 | ods_doc_oub_ship_order | wmsx-outbound.doc_oub_ship_order | 仪表盘、拣播校 |
| F2 | ods_doc_oub_ship_order_item | wmsx-outbound.doc_oub_ship_order_item | 拣播校 |
| F3 | ods_doc_oub_ship_order_exception | wmsx-outbound.doc_oub_ship_order_exception | 拣播校 |
| F4 | ods_doc_oub_ship_order_intercept | wmsx-outbound.doc_oub_ship_order_intercept | 拣播校 |
| F5 | ods_doc_oub_wave | wmsx-outbound.doc_oub_wave | 仪表盘 |
| F6 | ods_doc_oub_wave_opt | wmsx-outbound.doc_oub_wave_opt | 仪表盘 |
| F7 | ods_wms_task_header | wms-work.task_header（含明细见 F8） | 仪表盘 |
| F8 | ods_wms_task_detail | wms-work.task_detail | 仪表盘 |
| F9 | ods_doc_inv_process_plan | wmsx-invmanage.doc_inv_process_plan | 加工看板 |
| F10 | ods_doc_inv_process_task | wmsx-invmanage.doc_inv_process_task | 加工看板 |
| F11 | ods_doc_inv_process_task_target | wmsx-invmanage.doc_inv_process_task_target | 加工看板 |
| F12 | ods_doc_inv_process_task_raw | wmsx-invmanage.doc_inv_process_task_raw | 加工看板 |
| F13 | ods_doc_inv_process_operation | wmsx-invmanage.doc_inv_process_operation | 加工看板 |
| F14 | ods_doc_inv_process_operation_item | wmsx-invmanage.doc_inv_process_operation_item | 加工看板 |
| F15 | ods_inv_location_pick_frequency_day | wmsx-invmanage.inv_location_pick_frequency_day | 热力图 |
| F16 | ods_monitor_alert | wmsx-monitor（监控结果表，BI 按源表为准） | 监控看板 |
| S1 | dws_inv_location_stock_snap | wmsx-inventory 库存（口径见 §3.4） | 热力图 |
| S2 | dws_kpi_oms_pending | omsservice（口径见 §3.5） | 仪表盘 |
| S3 | dws_kpi_oms_shortage_top10 | omsservice（口径见 §3.5） | 仪表盘 |

> 字段清单为 **funeng 必需字段**；源表其他字段 BI 可一并带过来，不排斥。

---

## 3. DDL（Hologres / PostgreSQL 语法）

### 3.1 维度表（wmsx-basic）

```sql
-- D1 仓库
CREATE TABLE ods_wmsx.ods_bas_warehouse (
  id                bigint PRIMARY KEY,
  warehouse_code    text,
  warehouse_name    text,
  state             integer,          -- 1 启用
  is_delete         integer DEFAULT 0,
  create_time       timestamptz,
  update_time       timestamptz
);
COMMENT ON TABLE ods_wmsx.ods_bas_warehouse IS 'wmsx-basic.bas_warehouse 仓库维度';

-- D2 货主
CREATE TABLE ods_wmsx.ods_bas_owner (
  id                bigint PRIMARY KEY,
  owner_code        text,
  owner_name        text,
  state             integer,
  is_delete         integer DEFAULT 0,
  create_time       timestamptz,
  update_time       timestamptz
);
COMMENT ON TABLE ods_wmsx.ods_bas_owner IS 'wmsx-basic.bas_owner 货主维度';

-- D3 渠道（客户编码）
CREATE TABLE ods_wmsx.ods_bas_customer_code (
  id                bigint PRIMARY KEY,
  customer_code     text,
  customer_name     text,
  type              integer,          -- 客户类型（渠道=order_channel 对应类型，BI 按源表 type 保留）
  parent_id         bigint,
  state             integer,
  is_delete         integer DEFAULT 0
);
COMMENT ON TABLE ods_wmsx.ods_bas_customer_code IS 'wmsx-basic.sys_customer_code 渠道筛选';

-- D4 库区
CREATE TABLE ods_wmsx.ods_bas_stock_region (
  id                bigint PRIMARY KEY,
  warehouse_id      bigint,
  region_code       text,
  region_desc       text,
  state             integer,
  is_delete         integer DEFAULT 0
);

-- D5 库房区域
CREATE TABLE ods_wmsx.ods_bas_stock_area (
  id                bigint PRIMARY KEY,
  warehouse_id      bigint,
  stock_region_id   bigint,
  area_code         text,
  area_desc         text,
  state             integer,
  is_delete         integer DEFAULT 0
);

-- D6 库位
CREATE TABLE ods_wmsx.ods_bas_stock_location (
  id                bigint PRIMARY KEY,
  warehouse_id      bigint,
  stock_region_id   bigint,
  stock_area_id     bigint,
  location_code     text,
  aisle_code        text,             -- 巷道
  line_code         text,             -- 列/行
  floor_code        text,             -- 层
  state             integer,
  is_delete         integer DEFAULT 0
);
COMMENT ON TABLE ods_wmsx.ods_bas_stock_location IS '库位；热力图按 aisle/line/floor 摆放格子';
```

### 3.2 出库作业（wmsx-outbound + wms-work）

```sql
-- F1 发运单
CREATE TABLE ods_wmsx.ods_doc_oub_ship_order (
  id                bigint PRIMARY KEY,
  ship_order_code   text,
  warehouse_id      bigint NOT NULL,
  owner_id          bigint,
  business_id       integer,          -- 业务类型
  order_channel_id  integer,          -- 渠道
  wave_id           bigint,           -- 波次ID，空=未生成波次
  state             integer NOT NULL, -- SOStateEnum，见 §4.1
  storage_methods   integer,
  order_type        integer,
  expect_work_time  timestamptz,      -- 预计作业时间 → biz_date
  is_delete         integer DEFAULT 0,
  create_time       timestamptz,
  update_time       timestamptz
);
COMMENT ON TABLE ods_wmsx.ods_doc_oub_ship_order IS 'wmsx-outbound.doc_oub_ship_order';

-- F2 发运单商品明细
CREATE TABLE ods_wmsx.ods_doc_oub_ship_order_item (
  id                bigint PRIMARY KEY,
  ship_order_id     bigint NOT NULL,
  sku_id            bigint,
  sku_code          text,
  qty               numeric(18,4),    -- 件数
  is_delete         integer DEFAULT 0
);

-- F3 发运单异常
CREATE TABLE ods_wmsx.ods_doc_oub_ship_order_exception (
  id                bigint PRIMARY KEY,
  ship_order_id     bigint NOT NULL,
  exception_type    integer,          -- 异常类型码
  state             integer,          -- 0 未处理 / 1 已处理（wmsx 只统计 IN (0,1)）
  is_delete         integer DEFAULT 0,
  create_time       timestamptz
);

-- F4 发运单拦截（反拣池）
CREATE TABLE ods_wmsx.ods_doc_oub_ship_order_intercept (
  id                bigint PRIMARY KEY,
  ship_order_id     bigint NOT NULL,
  intercept_type    integer,          -- != 0 才统计
  intercept_state   integer,
  is_delete         integer DEFAULT 0,
  create_time       timestamptz
);

-- F5 波次
CREATE TABLE ods_wmsx.ods_doc_oub_wave (
  id                bigint PRIMARY KEY,
  wave_code         text,
  warehouse_id      bigint,
  owner_id          bigint,
  business_id       integer,
  pick_operate_type integer,          -- 拣货计件方式
  seed_operate_type integer,          -- 播种计件方式
  state             integer,
  is_delete         integer DEFAULT 0,
  create_time       timestamptz
);

-- F6 波次作业记录（打包/校验等节点按人按小时聚合）
CREATE TABLE ods_wmsx.ods_doc_oub_wave_opt (
  id                bigint PRIMARY KEY,
  wave_id           bigint,
  wave_code         text,
  warehouse_id      bigint,
  owner_id          bigint,
  node              integer,          -- WaveOptNodeEnum，VALIDATE=打包校验
  user_id           bigint,
  user_name         text,
  qty               numeric(18,4),
  opt_time          timestamptz,      -- 操作时间（按小时聚合）
  is_delete         integer DEFAULT 0
);
COMMENT ON TABLE ods_wmsx.ods_doc_oub_wave_opt IS '对应 kpiAggWaveUserHour 口径源表';

-- F7 任务头（wms-work）
CREATE TABLE ods_wmsx.ods_wms_task_header (
  id                bigint PRIMARY KEY,
  task_code         text,
  warehouse_id      bigint,
  owner_id          bigint,
  business_id       integer,
  task_type         integer,          -- 任务类型 → 节点 PICK/SEED/...（见 §4.2）
  refer_code        text,             -- 关联波次编码
  refer_id          bigint,
  state             integer,
  claim_by          text,             -- 领取人（优先）
  update_by         text,             -- 操作人（兜底）
  update_time       timestamptz,      -- 完成时间（按小时聚合）
  is_delete         integer DEFAULT 0
);

-- F8 任务明细（件数）
CREATE TABLE ods_wmsx.ods_wms_task_detail (
  id                bigint PRIMARY KEY,
  task_id           bigint NOT NULL,
  sku_id            bigint,
  fact_qty          numeric(18,4),    -- 实作件数 sumFactQty
  is_delete         integer DEFAULT 0
);
```

### 3.3 加工（wmsx-invmanage）

```sql
-- F9 加工计划
CREATE TABLE ods_wmsx.ods_doc_inv_process_plan (
  id                bigint PRIMARY KEY,
  plan_code         text,
  warehouse_id      bigint,
  owner_id          bigint,
  biz_line          integer,          -- 业务线
  plan_date         date,
  state             integer,
  is_delete         integer DEFAULT 0,
  create_time       timestamptz,
  finish_time       timestamptz
);

-- F10 加工任务
CREATE TABLE ods_wmsx.ods_doc_inv_process_task (
  id                bigint PRIMARY KEY,
  plan_id           bigint,
  task_code         text,
  warehouse_id      bigint,
  owner_id          bigint,
  process_type      integer,          -- 1/2 加工，3 拆卸
  state             integer,          -- 0初始 10加工中 20已加工 30上架中 40完成 -1取消，见 §4.3
  plan_qty          numeric(18,4),
  process_qty       numeric(18,4),    -- 加工数量
  dismounted_qty    numeric(18,4),    -- 拆卸数量
  temperature_zone  integer,          -- 温区
  is_delete         integer DEFAULT 0,
  create_time       timestamptz,
  update_time       timestamptz
);

-- F11 任务目标品
CREATE TABLE ods_wmsx.ods_doc_inv_process_task_target (
  id                bigint PRIMARY KEY,
  task_id           bigint NOT NULL,
  sku_id            bigint,
  sku_code          text,
  target_qty        numeric(18,4),
  share_qty         numeric(18,4),    -- 分摊数量（selectShareQtyJsonByTaskIds 口径）
  is_delete         integer DEFAULT 0
);

-- F12 任务原料
CREATE TABLE ods_wmsx.ods_doc_inv_process_task_raw (
  id                bigint PRIMARY KEY,
  task_id           bigint NOT NULL,
  sku_id            bigint,
  sku_code          text,
  raw_qty           numeric(18,4),
  is_delete         integer DEFAULT 0
);

-- F13 加工作业单
CREATE TABLE ods_wmsx.ods_doc_inv_process_operation (
  id                bigint PRIMARY KEY,
  task_id           bigint NOT NULL,
  operation_user    bigint,           -- 加工员
  state             integer,          -- 20 完成
  is_delete         integer DEFAULT 0,
  create_time       timestamptz
);

-- F14 加工作业明细
CREATE TABLE ods_wmsx.ods_doc_inv_process_operation_item (
  id                bigint PRIMARY KEY,
  operation_id      bigint NOT NULL,
  operate_qty       numeric(18,4),
  is_delete         integer DEFAULT 0
);

-- F15 库位拣货频次（日）
CREATE TABLE ods_wmsx.ods_inv_location_pick_frequency_day (
  id                bigint PRIMARY KEY,
  warehouse_id      bigint,
  owner_id          bigint,
  location_id       bigint,
  location_code     text,
  pick_frequency    integer,          -- 当日拣货次数
  stat_date         date,
  is_delete         integer DEFAULT 0
);
```

### 3.4 DWS 汇总层（BI 加工，2+1 张）

```sql
-- F16 监控告警明细（wmsx-monitor；源表以 BI 实际监控结果表为准，字段按本契约输出）
CREATE TABLE ods_wmsx.ods_monitor_alert (
  id                    bigint PRIMARY KEY,
  warehouse_id          bigint,
  owner_id              bigint,
  class_code            text,          -- 大类：商品/入库/库内/加工/出库/调拨/库存
  class_name            text,
  module_code           text,
  module_name           text,
  monitor_item_code     text,
  monitor_item_name     text,
  risk_level            integer,      -- 10 高 / 20 中 / 30 低
  state                 integer,      -- 告警状态（待处理/已处理，按源表）
  msg                   text,          -- 告警内容
  trigger_time          timestamptz,
  update_time           timestamptz,
  is_delete             integer DEFAULT 0
);
COMMENT ON TABLE ods_wmsx.ods_monitor_alert IS '监控异常看板 summary/moduleStats/trend24h/realtimeAlerts 数据源';

-- S1 库位库存快照（wmsx-inventory，口径 = staticsInvLocationByRegions/Areas/Locations 返回的库位维度库存量）
CREATE TABLE dws_wmsx.dws_inv_location_stock_snap (
  warehouse_id      bigint,
  owner_id          bigint,
  location_id       bigint,
  snap_time         timestamptz,      -- 快照时间（小时级）
  sku_count         integer,          -- 库位 SKU 数
  qty_total         numeric(18,4),    -- 库位库存总量（件）
  capacity          numeric(18,4),    -- 库位容量（若有，用于热力占比）
  PRIMARY KEY (warehouse_id, location_id, owner_id, snap_time)
);

-- S2 OMS 待处理订单（omsservice；口径 = KpiDashboardSummaryVO.omsPendingOrderCount）
CREATE TABLE dws_wmsx.dws_kpi_oms_pending (
  warehouse_id      bigint,
  owner_id          bigint,
  biz_date          date,
  pending_order_count bigint,         -- OMS 待下发/未下传订单数
  update_time       timestamptz,
  PRIMARY KEY (warehouse_id, owner_id, biz_date)
);

-- S3 OMS 商品缺口 Top10（口径 = omsShortageTop10）
CREATE TABLE dws_wmsx.dws_kpi_oms_shortage_top10 (
  warehouse_id      bigint,
  owner_id          bigint,
  biz_date          date,
  rank_no           integer,
  sku_code          text,
  sku_name          text,
  shortage_qty      numeric(18,4),
  update_time       timestamptz,
  PRIMARY KEY (warehouse_id, owner_id, biz_date, rank_no)
);
```

---

## 4. 加工/聚合逻辑（供 BI 核对口径；funeng 在 Holo 上执行）

### 4.1 SOStateEnum（发运单状态）— 来自 KpiDashboardFacade
- 已完成：DELIVERED、COMPLETE
- 未完成：ORIGIN、PARTALLOT、ALLOTTED、PARTPICK、PICKED、PARTSEED、SEEDED、PARTBOX、BOXED、PARTDELIVER（不含取消）
- 具体数值以 wmsx 枚举为准，BI 抽取时**保留原值**，由 funeng 翻译

### 4.2 仪表盘（KPI）
| 指标 | wmsx 逻辑 | Holo 实现 |
|---|---|---|
| 今日完成/未完成订单数（按业务） | `doc_oub_ship_order` 按 `state IN (完成/未完成)` + `business_id` 计数，`expect_work_time` 在今日 | F1 GROUP BY business_id |
| 30 天仓库进度 | 按 `business_id` 统计 originCount / allottedNoWave / waveCreated / pickingPart/Done / seedingPart/Done / boxingPart/Done / deliverPart/Done（按 state 区间） | F1 GROUP BY business_id, biz_date |
| 24h 发运作业时长分布 | `task_header` 按 `task_type→节点(PICK/SEED/…)`、`update_time` 小时、操作人（claim_by→update_by）、件数（sum fact_qty）聚合；计件方式取 wave.pick/seed_operate_type | F7+F8+F5 |
| 24h 拣货员 Top5 | 上一条按人汇总 units 取 Top5；打包校验(VALIDATE)节点由 `wave_opt` 按人按小时聚合 | F6 + F7 |
| OMS 待处理 / 缺口 Top10 | omsservice | S2 / S3 |

### 4.3 拣播校看板 — PickSeedValidateMonitorMapper.xml 原逻辑
```sql
-- 全局筛选：so.warehouse_id / owner_id IN / business_id IN / order_channel_id IN /
--          expect_work_time BETWEEN / storage_methods / order_type
-- 波次进度：按 wave_id + state 统计 waveCount(去重wave)、shipOrderCount、units=SUM(item.qty)
-- 任务进度：按 state 统计 pickInit/pickWorking/pickFinish、seedInit/seedWorking/seedFinish
-- 异常监控：doc_oub_ship_order_exception.state IN (0,1) → 未处理/已处理 单量、按 exception_type 分组
-- 反拣池：doc_oub_ship_order_intercept.intercept_type != 0 → 按 intercept_type/intercept_state 统计单量
```

### 4.4 加工看板 — DocInvProcessTaskMapper.xml 原逻辑
```sql
-- 任务统计：GROUP BY state → cnt, SUM(plan_qty), SUM(process_qty)
--   未完成量 under: state IN (20,30,40) AND process_qty < plan_qty；超额 over 同理反向
--   条件 state IN (0,10,20,30,40)
-- 拆卸任务统计：GROUP BY state → SUM(plan_qty), SUM(dismount_qty)，差异 diff = dismounted_qty <> plan_qty
-- 温区统计：按 temperature_zone 统计 state=0/10/20/30/40 的任务数
-- 周趋势：task JOIN operation(state=20) JOIN operation_item → 按 process_type(1,2 加工 / 3 拆卸) 统计任务数与 SUM(operate_qty)
```

### 4.5 库位热力图
- 三级下钻：库区(D4) → 库房区域(D5) → 库位(D6)，按 `warehouse_id` 过滤
- 库存热力：S1 取最新 snap_time，按 location 的 qty_total 着色
- 拣货频次热力：F15 按 location_id SUM(pick_frequency)（可按日期范围），取最大/最小/分位数着色

### 4.6 监控看板
- summary：F16 按 risk_level 汇总 count + totalCount
- moduleStats：按 class_code → module_code → monitor_item_code → risk_level 计数
- trend24h：按 trigger_time 小时 × risk_level 计数
- realtimeAlerts：按 trigger_time DESC 取最新 N 条

---

## 5. 枚举对照（需 BI 确认源值，funeng 负责翻译）

| 枚举 | 来源 | 说明 |
|---|---|---|
| SOStateEnum | wmsx-outbound | 发运单状态 |
| WaveOptNodeEnum | wmsx-outbound | 波次作业节点（VALIDATE 等） |
| task_type → 节点 | wms-work | 任务类型到 PICK/SEED 节点映射（KpiDashboardFacade.toNode） |
| exception_type / intercept_type / intercept_state | wmsx-outbound | 异常/拦截类型 |
| process_task.state / process_type | wmsx-invmanage | 见 §4.4 |
| risk_level | wmsx-monitor | 10 高 / 20 中 / 30 低 |

> 以上枚举数值 BI 抽取时原样保留；若 BI 可提供一份「枚举码表」到 `ods_wmsx.ods_sys_dict`（dict_code, item_value, item_name），funeng 可直接用，非必需。

---

## 6. 验收标准

1. 22 张表按 §3 DDL 落地，字段名/类型一致（多字段允许，少字段不允许）
2. 增量延迟满足 §1.3；维度表每日 02:00 前完成
3. **口径对齐**：每看板抽 3 个指标，Holo 聚合结果与 wmsx 线上接口（同一仓库/货主/日期）偏差为 0
4. BI 回传：实际 DDL、表负责人、调度任务名、告警联系人
5. 后续变更走「变更记录」并通知 funeng 侧

## 7. 变更记录

| 日期 | 版本 | 变更 | 发起 | BI 确认 |
|---|---|---|---|---|
| 2026-12-14 | v1.0 | 初稿 | 谷龙飞 | 待 |
| 2026-12-15 | v1.2 | 复查：6 项待修复均未处理（ODS 增量正常）；#6 货主表核实为业务全量非重复，funeng 侧已自行过滤 | funeng | 待 |
| 2026-12-14 | v1.1 | BI 已落表（schema=public，全部表已建、契约字段 100% 齐备，ODS 已有数据）。待办：①schema 变更已适配（funeng 读 HOLO_SCHEMA，默认 public）②下方「BI 待修复」5 项 | funeng | 待 |

## 8. BI 待修复（funeng 实测发现，2026-12-14）

| # | 问题 | 现象 | 影响 | 建议 |
|---|---|---|---|---|
| 1 | **加工表关联键断裂** | `ods_doc_inv_process_operation.task_id` 与 `ods_doc_inv_process_task.id` 交集为 0（task 12 万行 vs operation 29.5 万行，快照时间窗不一致）；`operation_item.operation_id→operation.id`、`task_target.task_id→task.id` 同样命中 0 | 加工看板的周趋势/加工员产能/目标品关联全部失效（现为空） | 重抽 task/task_target/operation_item，保证三张表与 operation 的外键可关联（同一调度时间窗） |
| 2 | `ods_doc_oub_wave_opt.node` 全部为 NULL | 1313 万行 node 全空 | 打包/校验节点无法归集（24h 时长分布缺 VALIDATE 节点） | 抽取时补 node 列（源表 doc_oub_wave_opt.node） |
| 3 | `ods_doc_inv_process_operation` 缺 `end_time` | wmsx 周趋势按 end_time 取近 7 天，funeng 暂用 create_time 近似 | 趋势口径偏差 | 补抽 end_time 列 |
| 4 | `ods_doc_oub_ship_order` 缺 `expect_ship_time` | wmsx 仓库进度按配送日期（今日+明日），funeng 暂用 expect_work_time | 进度口径偏差 | 补抽 expect_ship_time 列 |
| 5 | 4 张表为空 | `ods_monitor_alert`、`dws_inv_location_stock_snap`、`dws_kpi_oms_pending`、`dws_kpi_oms_shortage_top10` 均为 0 行 | 监控看板、OMS 缺口/待处理、热力图库存热力暂无数据 | 按 §1.3 频率开始灌数 |
| 6 | `ods_bas_owner` 11859 行 | **已核实非抽数重复**：id/owner_code 均唯一；是全量货主主数据（启用 7292 / 停用 4564 / state=2 3 条），其中 98 个名称重复属业务侧同名多账号（如「力天諾信有限公司（无效）」×10）。发运单实际只涉及 190 个货主 | 货主下拉过长 | funeng 已改为：只取 state=1，并按所选仓库近 30 天有发运单的货主过滤。**可选**：BI 补抽货主-仓库授权关系表（bas_warehouse_owner）可完全对齐 wmsx 下拉逻辑 |
