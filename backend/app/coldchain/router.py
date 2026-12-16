"""冷链物流看板接口（WMSX 看板管理 5 菜单迁移，数据源 Hologres / mock）。

前缀 /api/coldchain（与旧 /api/cold-chain Mock 接口区分）。
"""
from datetime import date
from typing import Optional

import json
from decimal import Decimal
from datetime import date as _date

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from app.coldchain import service
from app.cache_holo import cache_stats, clear_holo_cache
from app.holo import holo_health
from app.coldchain.schemas import (
    DimItem,
    KpiOmsGap,
    KpiSummary,
    KpiWarehouseProgress,
    LocationArea,
    LocationCell,
    LocationHeatValue,
    LocationRegion,
    MonitorAlert,
    MonitorModuleStat,
    MonitorSummary,
    MonitorTrendPoint,
    PickSeedExceptionMonitor,
    PickSeedReversePickPool,
    PickSeedTaskProgress,
    PickSeedWaveProgress,
    ProcessOverview,
)


WH = Query(default=None, description="仓库ID（ods_bas_warehouse.id）")
OWNER = Query(default=None, description="货主ID（ods_bas_owner.id）")


class _DecimalSafeJSONResponse(JSONResponse):
    """Hologres numeric → Decimal、date → iso 字符串，统一转为可 JSON 序列化类型。"""

    def render(self, content) -> bytes:
        def default(o):
            if isinstance(o, Decimal):
                return float(o)
            if isinstance(o, (_date,)):
                return o.isoformat()
            return str(o)
        return json.dumps(content, ensure_ascii=False, default=default, separators=(",", ":")).encode("utf-8")


router = APIRouter(default_response_class=_DecimalSafeJSONResponse)


def _with_source(data: dict, source: str) -> dict:
    return {**data, "source": source}


# ---------- 数据源体检 ----------
@router.get("/health", operation_id="coldchain_health")
def health(refresh: int = Query(default=0)) -> dict:
    """Hologres 连接与契约表体检：表是否存在、契约字段是否缺失（不含凭证）。
    refresh=1 时同时清空 Holo 查询缓存（运维强制刷新用）。"""
    cleared = clear_holo_cache() if refresh else None
    result = holo_health()
    result["cache"] = cache_stats()  # 当前生效的缓存 TTL 与条目数，用于验证部署配置是否生效
    if cleared is not None:
        result["cache_cleared"] = cleared
    return result


# ---------- 维度（筛选项由 Holo 维度表反向提供） ----------
@router.get("/dims/warehouses", response_model=list[DimItem], operation_id="coldchain_warehouses")
def list_warehouses() -> list[DimItem]:
    """仓库下拉"""
    return [DimItem(**r) for r in service.warehouses()]


@router.get("/dims/owners", response_model=list[DimItem], operation_id="coldchain_owners")
def list_owners(warehouse_id: Optional[int] = WH) -> list[DimItem]:
    """货主下拉（仅启用；传仓库时只返回该仓库近 30 天有业务的货主）"""
    return [DimItem(**r) for r in service.owners(warehouse_id)]


@router.get("/dims/channels", response_model=list[DimItem], operation_id="coldchain_channels")
def list_channels() -> list[DimItem]:
    """渠道下拉（拣播校筛选用）"""
    return [DimItem(**r) for r in service.channels()]


# ---------- 仪表盘 ----------
@router.get("/kpi/summary", response_model=KpiSummary, operation_id="coldchain_kpi_summary")
def kpi_summary(warehouse_id: Optional[int] = WH, owner_id: Optional[int] = OWNER, biz_date: Optional[date] = None) -> KpiSummary:
    """KPI 汇总：OMS 待处理、缺口 Top10、今日完成/未完成订单（按业务）"""
    data, source = service.kpi_summary(warehouse_id, owner_id, biz_date)
    return KpiSummary(**_with_source(data, source))


@router.get("/kpi/warehouse-progress-30days", response_model=list[KpiWarehouseProgress], operation_id="coldchain_kpi_progress")
def kpi_warehouse_progress(warehouse_id: Optional[int] = WH) -> list[KpiWarehouseProgress]:
    """30 天仓库作业进度（按业务类型分阶段计数）"""
    rows, source = service.kpi_warehouse_progress(warehouse_id)
    return [KpiWarehouseProgress(**r) for r in rows]


@router.get("/kpi/ship-operate-duration-24h", operation_id="coldchain_kpi_duration")
def kpi_ship_operate_duration_24h(warehouse_id: Optional[int] = WH, owner_id: Optional[int] = OWNER) -> dict:
    """24h 发运作业时长分布（按节点/小时/操作人）"""
    rows, source = service.kpi_ship_operate_duration_24h(warehouse_id, owner_id)
    return {"rows": rows, "source": source}


@router.get("/kpi/picker-top5-24h", operation_id="coldchain_kpi_picker_top5")
def kpi_picker_top5_24h(warehouse_id: Optional[int] = WH, owner_id: Optional[int] = OWNER) -> dict:
    """24h 拣货员效率 Top5 明细"""
    rows, source = service.kpi_picker_top5_24h(warehouse_id, owner_id)
    return {"rows": rows, "source": source}


@router.get("/kpi/oms-gap", response_model=KpiOmsGap, operation_id="coldchain_kpi_oms_gap")
def kpi_oms_gap(warehouse_id: Optional[int] = WH) -> KpiOmsGap:
    """OMS 商品缺口 / 未下传数"""
    data, source = service.kpi_oms_gap(warehouse_id)
    return KpiOmsGap(**_with_source(data, source))


# ---------- 拣播校看板 ----------
@router.get("/pick-seed/wave-progress", response_model=PickSeedWaveProgress, operation_id="coldchain_pick_seed_wave")
def pick_seed_wave_progress(warehouse_id: Optional[int] = WH, owner_id: Optional[int] = OWNER,
                            date_from: Optional[date] = None, date_to: Optional[date] = None) -> PickSeedWaveProgress:
    """波次进度：拣货/播种/校验 三阶段 pending-working-done"""
    data, source = service.pick_seed_wave_progress(warehouse_id, owner_id, date_from, date_to)
    return PickSeedWaveProgress(**_with_source(data, source))


@router.get("/pick-seed/task-progress", response_model=PickSeedTaskProgress, operation_id="coldchain_pick_seed_task")
def pick_seed_task_progress(warehouse_id: Optional[int] = WH, owner_id: Optional[int] = OWNER,
                            date_from: Optional[date] = None, date_to: Optional[date] = None) -> PickSeedTaskProgress:
    """任务进度：拣货/播种 init-working-finish"""
    data, source = service.pick_seed_task_progress(warehouse_id, owner_id, date_from, date_to)
    return PickSeedTaskProgress(**_with_source(data, source))


@router.get("/pick-seed/exception-monitor", response_model=PickSeedExceptionMonitor, operation_id="coldchain_pick_seed_exception")
def pick_seed_exception_monitor(warehouse_id: Optional[int] = WH, owner_id: Optional[int] = OWNER) -> PickSeedExceptionMonitor:
    """异常监控：已/未处理占比 + 按异常类型"""
    data, source = service.pick_seed_exception_monitor(warehouse_id, owner_id, None, None)
    return PickSeedExceptionMonitor(**_with_source(data, source))


@router.get("/pick-seed/reverse-pick-pool", response_model=PickSeedReversePickPool, operation_id="coldchain_pick_seed_reverse")
def pick_seed_reverse_pick_pool(warehouse_id: Optional[int] = WH, owner_id: Optional[int] = OWNER) -> PickSeedReversePickPool:
    """反拣池：按拦截类型/状态统计单量"""
    data, source = service.pick_seed_reverse_pick_pool(warehouse_id, owner_id, None, None)
    return PickSeedReversePickPool(**_with_source(data, source))


# ---------- 加工看板 ----------
@router.get("/process/overview", response_model=ProcessOverview, operation_id="coldchain_process_overview")
def process_overview(warehouse_id: Optional[int] = WH) -> ProcessOverview:
    """加工看板汇总（wmsx 11 个接口归并）"""
    data, source = service.process_overview(warehouse_id)
    return ProcessOverview(**_with_source(data, source))


# ---------- 监控看板 ----------
@router.get("/monitor/summary", response_model=MonitorSummary, operation_id="coldchain_monitor_summary")
def monitor_summary(warehouse_id: Optional[int] = WH) -> MonitorSummary:
    """监控点总数与高/中/低风险汇总"""
    data, source = service.monitor_summary(warehouse_id)
    return MonitorSummary(**_with_source(data, source))


@router.get("/monitor/module-stats", response_model=list[MonitorModuleStat], operation_id="coldchain_monitor_modules")
def monitor_module_stats(warehouse_id: Optional[int] = WH) -> list[MonitorModuleStat]:
    """按大类/模块/监控项/风险等级统计"""
    rows, source = service.monitor_module_stats(warehouse_id)
    return [MonitorModuleStat(**r) for r in rows]


@router.get("/monitor/trend-24h", response_model=list[MonitorTrendPoint], operation_id="coldchain_monitor_trend")
def monitor_trend_24h(warehouse_id: Optional[int] = WH) -> list[MonitorTrendPoint]:
    """24 小时风险趋势"""
    rows, source = service.monitor_trend_24h(warehouse_id)
    return [MonitorTrendPoint(**r) for r in rows]


@router.get("/monitor/realtime-alerts", response_model=list[MonitorAlert], operation_id="coldchain_monitor_alerts")
def monitor_realtime_alerts(warehouse_id: Optional[int] = WH, limit: int = Query(default=20, ge=1, le=200)) -> list[MonitorAlert]:
    """实时预警列表（最新 N 条）"""
    rows, source = service.monitor_realtime_alerts(warehouse_id, limit)
    return [MonitorAlert(**r) for r in rows]


# ---------- 库位热力图 ----------
@router.get("/location/regions", response_model=list[LocationRegion], operation_id="coldchain_location_regions")
def location_regions(warehouse_id: Optional[int] = WH) -> list[LocationRegion]:
    """一级：库区"""
    rows, _ = service.location_regions(warehouse_id)
    return [LocationRegion(**r) for r in rows]


@router.get("/location/areas", response_model=list[LocationArea], operation_id="coldchain_location_areas")
def location_areas(region_id: Optional[int] = Query(default=None, ge=1)) -> list[LocationArea]:
    """二级：库房区域（未传 region_id 返回空列表）"""
    if region_id is None:
        return []
    rows, _ = service.location_areas(region_id)
    return [LocationArea(**r) for r in rows]


@router.get("/location/cells", response_model=list[LocationCell], operation_id="coldchain_location_cells")
def location_cells(area_id: Optional[int] = Query(default=None, ge=1)) -> list[LocationCell]:
    """三级：库位格子（按巷道/列/层摆放；未传 area_id 返回空列表）"""
    if area_id is None:
        return []
    rows, _ = service.location_cells(area_id)
    return [LocationCell(**r) for r in rows]


@router.get("/location/heat", response_model=list[LocationHeatValue], operation_id="coldchain_location_heat")
def location_heat(area_id: Optional[int] = Query(default=None, ge=1)) -> list[LocationHeatValue]:
    """库位热力值：库存量 + 拣货频次（未传 area_id 返回空列表）"""
    if area_id is None:
        return []
    rows, _ = service.location_heat(area_id)
    return [LocationHeatValue(**r) for r in rows]
