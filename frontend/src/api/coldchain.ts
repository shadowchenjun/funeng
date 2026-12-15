/**
 * 冷链看板 API（WMSX 看板迁移，数据源 Hologres）。
 * 类型与后端 app/coldchain/schemas.py 一一对应，字段形态沿用 wmsx 接口 VO。
 */
import axios from 'axios'

const BASE = '/api/coldchain'

export type DataSource = 'mock' | 'holo'

export interface DimItem { id: number; name: string; code?: string | null }

export interface StageMetric { wave_count: number; ship_order_count: number; units: number }

export interface KpiSummary {
  source: DataSource
  oms_pending_order_count: number
  oms_shortage_top10: { sku_code: string; sku_name: string; shortage_qty: number }[]
  wms_pending_unsent_order_count: number
  today_completed_order_count_by_biz: Record<string, number>
  today_unfinished_order_count_by_biz: Record<string, number>
}

export interface KpiWarehouseProgress {
  business_id: number
  origin_count: number
  allotted_no_wave_count: number
  wave_created_count: number
  picking_part_count: number
  picking_done_count: number
  seeding_part_count: number
  seeding_done_count: number
  boxing_part_count: number
  boxing_done_count: number
  deliver_part_count: number
  deliver_done_count: number
}

export interface KpiOperateHourUser {
  user_name: string
  node: string
  operate_type: number | null
  hour: number
  units: number
}

export interface KpiOmsGap {
  source: DataSource
  goods_gap: { sku_code: string; sku_name: string; gap_qty: number }[]
  not_down_count: number
}

export interface PickSeedWaveProgress extends Record<string, StageMetric | DataSource> {
  source: DataSource
  pick_pending: StageMetric
  pick_working: StageMetric
  pick_done: StageMetric
  seed_pending: StageMetric
  seed_working: StageMetric
  seed_done: StageMetric
  verify_pending: StageMetric
  verify_working: StageMetric
  verify_done: StageMetric
}

export interface PickSeedTaskProgress extends Record<string, StageMetric | DataSource> {
  source: DataSource
  pick_init: StageMetric
  pick_working: StageMetric
  pick_finish: StageMetric
  seed_init: StageMetric
  seed_working: StageMetric
  seed_finish: StageMetric
}

export interface ExceptionTypeStat { type_code: number; type_name: string; unprocessed_count: number; processed_count: number }

export interface PickSeedExceptionMonitor {
  source: DataSource
  unprocessed_count: number
  processed_count: number
  unprocessed_ratio: number
  processed_ratio: number
  type_list: ExceptionTypeStat[]
}

export interface InterceptStateStat { state_code: number; state_name: string; ship_order_count: number }
export interface InterceptTypeStat { type_code: number; type_name: string; state_list: InterceptStateStat[] }
export interface PickSeedReversePickPool { source: DataSource; type_list: InterceptTypeStat[] }

export interface ProcessTaskStat {
  state: number; cnt: number; plan_qty: number; process_qty: number
  under_cnt: number; under_qty: number; over_cnt: number; over_qty: number
}
export interface ProcessSplitTaskStat { state: number; cnt: number; plan_qty: number; dismounted_qty: number; diff_cnt: number; diff_qty: number }
export interface ProcessTemperatureZoneStat {
  temperature_zone: number | null; origin_count: number; processing_count: number; processed_count: number; putting_count: number; finish_count: number
}
export interface ProcessWeeklyTrendItem {
  stat_date: string; process_task_count: number; dismount_task_count: number; process_task_qty: number; dismount_task_qty: number
}
export interface ProcessOverview {
  source: DataSource
  plan_stats: Record<string, unknown>[]
  task_stats: ProcessTaskStat[]
  split_task_stats: ProcessSplitTaskStat[]
  temperature_zone_stats: ProcessTemperatureZoneStat[]
  biz_line_distribution: Record<string, unknown>[]
  operator_stats: Record<string, unknown>[]
  weekly_trend: ProcessWeeklyTrendItem[]
  focus: Record<string, unknown>
}

export interface MonitorSummary { source: DataSource; total_count: number; high_count: number; mid_count: number; low_count: number }
export interface MonitorModuleStat {
  class_code: string; class_name: string; module_code: string | null; module_name: string | null
  monitor_item_code: string | null; monitor_item_name: string | null; risk_level: number; count: number
}
export interface MonitorTrendPoint { hour: string; risk_level: number; count: number }
export interface MonitorAlert {
  id: number; class_name: string | null; module_name: string | null; monitor_item_name: string | null
  risk_level: number; state: number | null; msg: string | null; trigger_time: string | null
}

export interface LocationRegion { id: number; name: string; warehouse_id: number }
export interface LocationArea { id: number; name: string; region_id: number }
export interface LocationCell { id: number; code: string; aisle: string | null; line: string | null; floor: string | null; state: number | null }
export interface LocationHeatValue { location_id: number; qty_total: number; pick_frequency: number }

export interface DashboardFilter {
  warehouse_id: number | null
  owner_id: number | null
  biz_date?: string
}

const get = <T>(url: string, params?: Record<string, unknown>) => axios.get<T>(url, { params })

export const coldchainApi = {
  dims: {
    warehouses: () => get<DimItem[]>(`${BASE}/dims/warehouses`).then(r => r.data),
    owners: (warehouseId: number | null = null) => get<DimItem[]>(`${BASE}/dims/owners`, { warehouse_id: warehouseId }).then(r => r.data),
    channels: () => get<DimItem[]>(`${BASE}/dims/channels`).then(r => r.data)
  },
  kpi: {
    summary: (f: DashboardFilter) => get<KpiSummary>(`${BASE}/kpi/summary`, { ...f }).then(r => r.data),
    warehouseProgress: (warehouseId: number | null) => get<KpiWarehouseProgress[]>(`${BASE}/kpi/warehouse-progress-30days`, { warehouse_id: warehouseId }).then(r => r.data),
    shipOperateDuration24h: (f: DashboardFilter) => get<{ rows: KpiOperateHourUser[]; source: DataSource }>(`${BASE}/kpi/ship-operate-duration-24h`, { ...f }).then(r => r.data),
    pickerTop5: (warehouseId: number | null) => get<{ rows: KpiOperateHourUser[]; source: DataSource }>(`${BASE}/kpi/picker-top5-24h`, { warehouse_id: warehouseId }).then(r => r.data),
    omsGap: (warehouseId: number | null) => get<KpiOmsGap>(`${BASE}/kpi/oms-gap`, { warehouse_id: warehouseId }).then(r => r.data)
  },
  pickSeed: {
    waveProgress: (f: DashboardFilter) => get<PickSeedWaveProgress>(`${BASE}/pick-seed/wave-progress`, { ...f }).then(r => r.data),
    taskProgress: (f: DashboardFilter) => get<PickSeedTaskProgress>(`${BASE}/pick-seed/task-progress`, { ...f }).then(r => r.data),
    exceptionMonitor: (f: DashboardFilter) => get<PickSeedExceptionMonitor>(`${BASE}/pick-seed/exception-monitor`, { ...f }).then(r => r.data),
    reversePickPool: (f: DashboardFilter) => get<PickSeedReversePickPool>(`${BASE}/pick-seed/reverse-pick-pool`, { ...f }).then(r => r.data)
  },
  process: {
    overview: (warehouseId: number | null) => get<ProcessOverview>(`${BASE}/process/overview`, { warehouse_id: warehouseId }).then(r => r.data)
  },
  monitor: {
    summary: (warehouseId: number | null) => get<MonitorSummary>(`${BASE}/monitor/summary`, { warehouse_id: warehouseId }).then(r => r.data),
    moduleStats: (warehouseId: number | null) => get<MonitorModuleStat[]>(`${BASE}/monitor/module-stats`, { warehouse_id: warehouseId }).then(r => r.data),
    trend24h: (warehouseId: number | null) => get<MonitorTrendPoint[]>(`${BASE}/monitor/trend-24h`, { warehouse_id: warehouseId }).then(r => r.data),
    realtimeAlerts: (warehouseId: number | null, limit = 20) => get<MonitorAlert[]>(`${BASE}/monitor/realtime-alerts`, { warehouse_id: warehouseId, limit }).then(r => r.data)
  },
  location: {
    regions: (warehouseId: number | null) => get<LocationRegion[]>(`${BASE}/location/regions`, { warehouse_id: warehouseId }).then(r => r.data),
    areas: (regionId: number) => get<LocationArea[]>(`${BASE}/location/areas`, { region_id: regionId }).then(r => r.data),
    cells: (areaId: number) => get<LocationCell[]>(`${BASE}/location/cells`, { area_id: areaId }).then(r => r.data),
    heat: (areaId: number) => get<LocationHeatValue[]>(`${BASE}/location/heat`, { area_id: areaId }).then(r => r.data)
  }
}
