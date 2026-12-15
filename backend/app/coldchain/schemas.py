"""冷链看板（WMSX 看板迁移）接口模型。

字段形态与 wmsx 线上接口 VO 保持一致，便于前端 1:1 迁移图表逻辑；
Holo 落表后由 service 层按同一形态聚合，前端不感知数据源切换。
"""
from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class DimItem(BaseModel):
    id: int
    name: str
    code: Optional[str] = None


class DataSource(BaseModel):
    """所有响应的公共尾部：标记数据来源，便于联调与排障。"""
    source: Literal["mock", "holo"] = "mock"


# ---------- 仪表盘 KPI ----------
class KpiSummary(DataSource):
    oms_pending_order_count: int = 0
    oms_shortage_top10: list[dict[str, Any]] = Field(default_factory=list)
    wms_pending_unsent_order_count: int = 0
    today_completed_order_count_by_biz: dict[str, int] = Field(default_factory=dict)
    today_unfinished_order_count_by_biz: dict[str, int] = Field(default_factory=dict)


class KpiWarehouseProgress(BaseModel):
    business_id: int
    origin_count: int = 0
    allotted_no_wave_count: int = 0
    wave_created_count: int = 0
    picking_part_count: int = 0
    picking_done_count: int = 0
    seeding_part_count: int = 0
    seeding_done_count: int = 0
    boxing_part_count: int = 0
    boxing_done_count: int = 0
    deliver_part_count: int = 0
    deliver_done_count: int = 0


class KpiOperateHourUser(BaseModel):
    user_name: str
    node: str
    operate_type: Optional[int] = None
    hour: int
    units: float = 0


class KpiOmsGap(DataSource):
    goods_gap: list[dict[str, Any]] = Field(default_factory=list)
    not_down_count: int = 0


# ---------- 拣播校 ----------
class StageMetric(BaseModel):
    wave_count: int = 0
    ship_order_count: int = 0
    units: float = 0


class PickSeedWaveProgress(DataSource):
    pick_pending: StageMetric = Field(default_factory=StageMetric)
    pick_working: StageMetric = Field(default_factory=StageMetric)
    pick_done: StageMetric = Field(default_factory=StageMetric)
    seed_pending: StageMetric = Field(default_factory=StageMetric)
    seed_working: StageMetric = Field(default_factory=StageMetric)
    seed_done: StageMetric = Field(default_factory=StageMetric)
    verify_pending: StageMetric = Field(default_factory=StageMetric)
    verify_working: StageMetric = Field(default_factory=StageMetric)
    verify_done: StageMetric = Field(default_factory=StageMetric)


class PickSeedTaskProgress(DataSource):
    pick_init: StageMetric = Field(default_factory=StageMetric)
    pick_working: StageMetric = Field(default_factory=StageMetric)
    pick_finish: StageMetric = Field(default_factory=StageMetric)
    seed_init: StageMetric = Field(default_factory=StageMetric)
    seed_working: StageMetric = Field(default_factory=StageMetric)
    seed_finish: StageMetric = Field(default_factory=StageMetric)


class ExceptionTypeStat(BaseModel):
    type_code: int
    type_name: str
    unprocessed_count: int = 0
    processed_count: int = 0


class PickSeedExceptionMonitor(DataSource):
    unprocessed_count: int = 0
    processed_count: int = 0
    unprocessed_ratio: float = 0
    processed_ratio: float = 0
    type_list: list[ExceptionTypeStat] = Field(default_factory=list)


class InterceptStateStat(BaseModel):
    state_code: int
    state_name: str
    ship_order_count: int = 0


class InterceptTypeStat(BaseModel):
    type_code: int
    type_name: str
    state_list: list[InterceptStateStat] = Field(default_factory=list)


class PickSeedReversePickPool(DataSource):
    type_list: list[InterceptTypeStat] = Field(default_factory=list)


# ---------- 加工看板 ----------
class ProcessTaskStat(BaseModel):
    state: int
    cnt: int = 0
    plan_qty: float = 0
    process_qty: float = 0
    under_cnt: int = 0
    under_qty: float = 0
    over_cnt: int = 0
    over_qty: float = 0


class ProcessSplitTaskStat(BaseModel):
    state: int
    cnt: int = 0
    plan_qty: float = 0
    dismounted_qty: float = 0
    diff_cnt: int = 0
    diff_qty: float = 0


class ProcessTemperatureZoneStat(BaseModel):
    temperature_zone: Optional[int] = None
    origin_count: int = 0
    processing_count: int = 0
    processed_count: int = 0
    putting_count: int = 0
    finish_count: int = 0


class ProcessWeeklyTrendItem(BaseModel):
    stat_date: date
    process_task_count: int = 0
    dismount_task_count: int = 0
    process_task_qty: float = 0
    dismount_task_qty: float = 0


class ProcessOverview(DataSource):
    """加工看板一次拉取：11 个 wmsx 接口归并为一个响应。"""
    plan_stats: list[dict[str, Any]] = Field(default_factory=list)
    task_stats: list[ProcessTaskStat] = Field(default_factory=list)
    split_task_stats: list[ProcessSplitTaskStat] = Field(default_factory=list)
    temperature_zone_stats: list[ProcessTemperatureZoneStat] = Field(default_factory=list)
    biz_line_distribution: list[dict[str, Any]] = Field(default_factory=list)
    operator_stats: list[dict[str, Any]] = Field(default_factory=list)
    weekly_trend: list[ProcessWeeklyTrendItem] = Field(default_factory=list)
    focus: dict[str, Any] = Field(default_factory=dict)


# ---------- 监控看板 ----------
class MonitorSummary(DataSource):
    total_count: int = 0
    high_count: int = 0
    mid_count: int = 0
    low_count: int = 0


class MonitorModuleStat(BaseModel):
    class_code: Optional[str] = None
    class_name: Optional[str] = None
    module_code: Optional[str] = None
    module_name: Optional[str] = None
    monitor_item_code: Optional[str] = None
    monitor_item_name: Optional[str] = None
    risk_level: int
    count: int = 0


class MonitorTrendPoint(BaseModel):
    hour: str
    risk_level: int
    count: int = 0


class MonitorAlert(BaseModel):
    id: int
    class_name: Optional[str] = None
    module_name: Optional[str] = None
    monitor_item_name: Optional[str] = None
    risk_level: int
    state: Optional[int] = None
    msg: Optional[str] = None
    trigger_time: Optional[str] = None


# ---------- 库位热力图 ----------
class LocationRegion(BaseModel):
    id: int
    name: str
    warehouse_id: int


class LocationArea(BaseModel):
    id: int
    name: str
    region_id: int


class LocationCell(BaseModel):
    id: int
    code: str
    aisle: Optional[str] = None
    line: Optional[str] = None
    floor: Optional[str] = None
    state: Optional[int] = None


class LocationHeatValue(BaseModel):
    location_id: int
    qty_total: float = 0
    pick_frequency: float = 0
