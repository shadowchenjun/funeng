# Sprint 0 盘点表：wmsx-ops-console「看板管理」5 个菜单

> 源码：`wmsx-ops-console` @ `eb44ad15`（master）；后端 `wmsx-outbound` / `wmsx-invmanage` 已 clone 到本地对照
> 配套计划：`docs/plans/2026-12-14-wmsx-dashboard-coldchain-migration.md`

## 1. 技术栈对照

| 维度 | wmsx-ops-console | funeng frontend |
|---|---|---|
| 框架 | Vue 3.5 + **Options API 为主**（`data()/methods`） | Vue 3 + `<script setup>` + TS |
| UI | Element Plus 2.13 | Element Plus 2.5 |
| 图表 | ECharts 6（`@/utils/echarts` 按需注册 Bar/Line/Pie + Title/Tooltip/Legend/Grid/Dataset/AxisPointer/MarkLine） | 无 ECharts，需新增 |
| 状态 | 无 pinia 依赖（看板页未用） | pinia |
| 请求 | axios 封装 `@/utils/request`，`withCredentials` + `Authorization: Bearer <gwat>`（sessionStorage），header 固定 `device_type/device/environment` | axios 直调 `/api/*` |

## 2. 页面 → 文件 → 接口 清单

### 2.1 核心KPI仪表盘 `/dashboard/kpi/core`（菜单名「仪表盘」）
- 组件：`src/views/dashboard/kpi.vue`（1353 行，Options API）
- 依赖组件：`WarehouseSelect`、`OwnerSelect`；`v-perm="'ops:core:query'"`
- 接口（4 + 2）：

| 接口 | 后端服务 | 路径 |
|---|---|---|
| queryKpiDashboardSummary | wmsx-outbound | `POST /wmsx-outbound/a/o/kpiDashboard/summary` |
| queryWarehouseProgress30Days | wmsx-outbound | `POST …/kpiDashboard/warehouseProgress30Days` |
| queryShipOperateDuration24h | wmsx-outbound | `POST …/kpiDashboard/shipOperateDuration24h` |
| queryPickerPerformanceTop524h | wmsx-outbound | `POST …/kpiDashboard/pickerPerformanceTop5_24h` |
| queryGoodsGap | **omsservice** | `POST /omsservice/ai/orderGoodsShortfallSum/queryGoodsGap` |
| selectNotDownCount | **omsservice** | `POST /omsservice/ai/orderSplitCenter/selectNotDownCount` |
| getSysParamByCode | wmsx-basic | `POST …/sysParam/getByCode` |

后端：`wmsx-outbound-web/.../controller/KpiDashboardController.java`（`@RequestMapping("/a/o/kpiDashboard")`）。

### 2.2 库位热力图 `/dashboard/location/heatmap`
- 组件：`src/views/dashboard/location/heatmap.vue`（114 行容器）+ `components/AreaView.vue` / `ZoneView.vue` / `LocationView.vue` / `LocationModal.vue`
- 三级下钻：库区 → 库房区域 → 库位；热力图为 **DOM 色块渲染**（非 ECharts heatmap），`queryForHeatMap` 提供拣货频次
- ⚠️ 含**写操作**：`bindLocation` / `unbindLocation` / `rebindLocation`（LocationView），迁移时需确认是否保留
- 接口：

| 接口 | 服务 | 路径 |
|---|---|---|
| getStockRegions | wmsx-basic | `POST …/basStockRegion/getList4Select` |
| getStockAreas | wmsx-basic | `POST …/basStockArea/getListByWarehouseId` |
| getLocationSimpleDtoList | wmsx-basic | `POST …/basStockLocation/getLocationSimpleDtoList` |
| bindLocation / unbindLocation / rebindLocation | wmsx-basic | `POST …/basStockLocation/{bind,unbind,rebind}Location` |
| get (stock area) | wmsx-basic | `POST …/basStockArea/get` |
| staticsInvLocationByRegions / ByAreas / ByLocations | **wmsx-inventory** | `POST /wmsx-inventory/a/o/invQuery/staticsInvLocationBy…` |
| queryForHeatMap | wmsx-invmanage | `POST /wmsx-invmanage/a/o/locationPickFrequency/queryForHeatMap` |

后端：`wmsx-invmanage-servicehost/.../LocationPickFrequencyController.java`；bas 库位接口在 wmsx-basic（**不在本项目 3 个后端仓库内**）。

### 2.3 监控看板 `/monitor/kanban`（菜单名「监控异常看板」）
- 组件：`src/views/monitor/kanban/index.vue` + `components/DetailDialog.vue`（共 2087 行）；`v-perm="'ops:kanban:query'"`
- 依赖：`src/views/monitor/js/kanban.js`（业务常量/映射，需一并迁移）
- 时钟 `setInterval` 1s（已 `clearInterval`）
- 接口（4，全部 **wmsx-monitor** 服务，**后端源码不在本项目 3 个仓库内**）：

| 接口 | 路径 |
|---|---|
| querySummary | `POST /wmsx-monitor/a/o/monitor/kanban/summary` |
| queryModuleStats | `POST …/moduleStats` |
| queryTrend24h | `POST …/trend24h` |
| queryRealtimeAlerts | `POST …/realtimeAlerts` |

### 2.4 拣播校看板 `/dashboard/pickSeedValidate/monitor`
- 组件：`src/views/dashboard/pickSeedValidateMonitor/index.vue`（576 行）+ `components/WaveProgressCard.vue`
- 依赖组件：`WarehouseSelect`、`OwnerSelect`、`ChannelSelect`；`getWMSDict` 字典
- 时钟 `setInterval` 1s（已清理）
- 接口（4，全部 wmsx-outbound）：`POST /wmsx-outbound/a/o/pickSeedValidateMonitor/{waveProgress,taskProgress,exceptionMonitor,reversePickPool}`
- 后端：`wmsx-outbound-web/.../PickSeedValidateMonitorController.java`

### 2.5 加工看板 `/dashboard/process/work`
- 组件：`src/views/dashboard/process/work.vue`（1161 行）
- 依赖组件：`WarehouseSelect`、`OwnerSelect`
- 接口（11，全部 wmsx-invmanage）：`POST /wmsx-invmanage/p/o/processKanban/{processPlanStatCount, processTaskStatCount, processSplitTaskStatCount, taskCount, processBusinessCount, operationOrderProgressByProcessCount, operationOrderProgressBySplitCount, processMaterialProductCount, processTargetProductCount, processOperaterCount, processTaskTrendCount}`
- 后端：`wmsx-invmanage-servicehost/.../ProcessKanbanController.java`（注意前缀是 **`/p/o/`**，非 `a/o`）

### 2.6 公共依赖（5 页共用）
- `@/components/select/WarehouseSelect.vue`（212 行）→ `basWarehouse/getList4Select`（wmsx-basic）
- `@/components/select/OwnerSelect.vue`（244 行）→ `basOwner/getList4Select`（wmsx-basic）
- `@/components/select/ChannelSelect.vue`（322 行）→ `sysCustomerCode/queryByType`、`getCustomerTypeAndParentId`（wmsx-basic）
- `@/components/message/message`（showErrorAlert/showConfirm/showErrorMsg）、`@/utils/echarts`、`THEME` 色板

## 3. 后端服务分布（决定代理层设计）

| 服务 | 是否在项目仓库 | 涉及页面 |
|---|---|---|
| wmsx-outbound | ✅ 已 clone | 仪表盘、拣播校 |
| wmsx-invmanage | ✅ 已 clone | 加工看板、热力图拣货频次 |
| wmsx-basic | ❌ | 仓库/货主/渠道下拉、库位 CRUD、系统参数 |
| wmsx-inventory | ❌ | 热力图库存统计 |
| wmsx-monitor | ❌ | 监控看板全部 |
| omsservice | ❌ | 仪表盘缺口/未下传数 |

## 4. 鉴权
- 前端：`Authorization: Bearer <gwat>`，`gwat` 来自 SSO 登录后写入 sessionStorage；`withCredentials=true`。
- 后端接口**无方法级权限注解**，权限由前端 `v-perm` 指令 + 网关 Bearer 校验控制（权限码：`ops:core:query`、`ops:kanban:query`）。
- → funeng 代理层需要一个 **wmsx 系统账号换取 gwat** 的方案，或由网关开白名单/服务间 token。**这是 Sprint 3 前必须拍板的事项。**

## 5. 迁移工作量估算（粗）

| 页面 | 源码行 | 接口数 | 难点 | 估时 |
|---|---|---|---|---|
| 仪表盘 | 1353 | 7 | 跨 3 服务（outbound/oms/basic） | 1.5d |
| 库位热力图 | ~1100（4 组件） | 9 | 三级下钻 + DOM 热力 + 写操作取舍 | 2d |
| 监控看板 | 2087 | 4 | 最大页面，kanban.js 常量迁移 | 2d |
| 拣播校看板 | 576 + Card | 4 | 相对简单 | 1d |
| 加工看板 | 1161 | 11 | 11 个接口字段映射 | 1.5d |
| 公共：3 Select + echarts 封装 + 后端代理 | — | — | 代理层 + 鉴权 | 2d |
| **合计** | | **35** | | **~10 人日** |
