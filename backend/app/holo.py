"""
Hologres 只读引擎（BI 抽数契约数据源）。

与业务库 engine 并列：仅当 HOLO_DATABASE_URL 配置时才创建，始终只读；
未配置时 get_holo_engine() 返回 None，调用方回退 mock。
"""
import logging
import time
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

import os

from app.config import HOLO_DATABASE_URL

# BI 实际建表所在 schema（契约建议 ods_wmsx/dws_wmsx，BI 落在 public；按实际覆盖）
HOLO_SCHEMA = os.getenv("HOLO_SCHEMA", "public")

logger = logging.getLogger(__name__)

_holo_engine = None
_holo_checked = False
_holo_failed_at = 0.0
_RETRY_SECONDS = 30.0


def get_holo_engine():
    """返回 Hologres 只读 engine。
    成功后缓存；探测失败则 30s 后允许重试（容器刚启动时首次连接常失败，不能永久回退 mock）。"""
    global _holo_engine, _holo_checked, _holo_failed_at
    if _holo_checked:
        if _holo_engine is not None or (time.time() - _holo_failed_at) < _RETRY_SECONDS:
            return _holo_engine
        _holo_checked = False  # 超过冷却期，重试
    if not HOLO_DATABASE_URL:
        return None
    _holo_checked = True
    url = HOLO_DATABASE_URL
    for scheme in ("postgres://", "postgresql://"):
        if url.startswith(scheme):
            url = "postgresql+psycopg://" + url[len(scheme):]
            break
    try:
        engine = create_engine(
            url,
            poolclass=NullPool,
            connect_args={"prepare_threshold": None, "connect_timeout": 5},
        )
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        _holo_engine = engine
        logger.info("Hologres 数据源已连接")
    except Exception as exc:  # noqa: BLE001 - 启动期探测失败不应阻塞服务
        logger.warning("Hologres 数据源暂不可用，%ss 后重试: %s", int(_RETRY_SECONDS), exc)
        _holo_engine = None
        _holo_failed_at = time.time()
    return _holo_engine


def reset_holo_engine() -> None:
    """测试用：清空缓存的 engine 探测结果。"""
    global _holo_engine, _holo_checked, _holo_failed_at
    _holo_engine = None
    _holo_checked = False
    _holo_failed_at = 0.0


# ---------- 契约体检：表是否存在、契约字段是否齐全（不暴露凭证） ----------
# 契约表 → funeng 必需字段（与 docs/plans/2026-12-14-wmsx-bi-holo-data-contract.md §3 一致）
CONTRACT_TABLES: dict[str, tuple[str, ...]] = {
    "ods_wmsx.ods_bas_warehouse": ("id", "warehouse_name", "warehouse_code", "is_delete"),
    "ods_wmsx.ods_bas_owner": ("id", "owner_name", "owner_code", "is_delete"),
    "ods_wmsx.ods_bas_customer_code": ("id", "customer_name", "customer_code", "is_delete"),
    "ods_wmsx.ods_bas_stock_region": ("id", "warehouse_id", "region_desc", "is_delete"),
    "ods_wmsx.ods_bas_stock_area": ("id", "warehouse_id", "stock_region_id", "area_desc", "is_delete"),
    "ods_wmsx.ods_bas_stock_location": ("id", "warehouse_id", "stock_region_id", "stock_area_id", "location_code", "aisle_code", "line_code", "floor_code", "is_delete"),
    "ods_wmsx.ods_doc_oub_ship_order": ("id", "warehouse_id", "owner_id", "business_id", "order_channel_id", "wave_id", "state", "storage_methods", "order_type", "expect_work_time", "is_delete"),
    "ods_wmsx.ods_doc_oub_ship_order_item": ("id", "ship_order_id", "qty", "is_delete"),
    "ods_wmsx.ods_doc_oub_ship_order_exception": ("id", "ship_order_id", "exception_type", "state", "is_delete"),
    "ods_wmsx.ods_doc_oub_ship_order_intercept": ("id", "ship_order_id", "intercept_type", "intercept_state", "is_delete"),
    "ods_wmsx.ods_doc_oub_wave": ("id", "warehouse_id", "owner_id", "pick_operate_type", "seed_operate_type", "is_delete"),
    "ods_wmsx.ods_doc_oub_wave_opt": ("id", "wave_id", "warehouse_id", "owner_id", "node", "user_name", "qty", "opt_time", "is_delete"),
    "ods_wmsx.ods_wms_task_header": ("id", "warehouse_id", "owner_id", "business_id", "task_type", "refer_code", "claim_by", "update_by", "update_time", "is_delete"),
    "ods_wmsx.ods_wms_task_detail": ("id", "task_id", "fact_qty", "is_delete"),
    "ods_wmsx.ods_doc_inv_process_plan": ("id", "warehouse_id", "owner_id", "state", "is_delete"),
    "ods_wmsx.ods_doc_inv_process_task": ("id", "plan_id", "warehouse_id", "owner_id", "process_type", "state", "plan_qty", "process_qty", "dismounted_qty", "temperature_zone", "is_delete"),
    "ods_wmsx.ods_doc_inv_process_task_target": ("id", "task_id", "target_qty", "is_delete"),
    "ods_wmsx.ods_doc_inv_process_task_raw": ("id", "task_id", "raw_qty", "is_delete"),
    "ods_wmsx.ods_doc_inv_process_operation": ("id", "task_id", "operation_user", "state", "is_delete"),
    "ods_wmsx.ods_doc_inv_process_operation_item": ("id", "operation_id", "operate_qty", "is_delete"),
    "ods_wmsx.ods_inv_location_pick_frequency_day": ("id", "warehouse_id", "owner_id", "location_id", "location_code", "pick_frequency", "stat_date", "is_delete"),
    "ods_wmsx.ods_monitor_alert": ("id", "warehouse_id", "owner_id", "class_code", "class_name", "module_code", "module_name", "monitor_item_code", "monitor_item_name", "risk_level", "state", "msg", "trigger_time", "is_delete"),
    "dws_wmsx.dws_inv_location_stock_snap": ("warehouse_id", "location_id", "owner_id", "snap_time", "qty_total"),
    "dws_wmsx.dws_kpi_oms_pending": ("warehouse_id", "owner_id", "biz_date", "pending_order_count"),
    "dws_wmsx.dws_kpi_oms_shortage_top10": ("warehouse_id", "owner_id", "biz_date", "rank_no", "sku_code", "sku_name", "shortage_qty"),
}


def holo_health() -> dict:
    """契约体检结果：配置/连通状态 + 每张契约表的存在性与缺失字段，供 BI 对 DDL。不含任何凭证信息。"""
    result: dict = {"configured": bool(HOLO_DATABASE_URL), "reachable": False, "error": None, "schema": HOLO_SCHEMA,
                    "tables": [], "missing_tables": [], "tables_with_missing_columns": []}
    engine = get_holo_engine()
    if engine is None:
        result["error"] = "未配置 HOLO_DATABASE_URL 或连接失败（详见服务日志）" if HOLO_DATABASE_URL else "未配置 HOLO_DATABASE_URL"
        return result
    result["reachable"] = True
    try:
        with engine.connect() as conn:
            for table, required in CONTRACT_TABLES.items():
                schema, name = HOLO_SCHEMA, table.split(".", 1)[1]
                cols = [r[0] for r in conn.execute(text(
                    "SELECT column_name FROM information_schema.columns WHERE table_schema = :s AND table_name = :n ORDER BY ordinal_position"
                ), {"s": schema, "n": name})]
                full = f"{schema}.{name}"
                if not cols:
                    result["missing_tables"].append(full)
                    continue
                missing = [c for c in required if c not in cols]
                result["tables"].append(full)
                if missing:
                    result["tables_with_missing_columns"].append({"table": full, "missing_columns": missing})
    except Exception as exc:  # noqa: BLE001
        result["error"] = f"体检查询失败: {exc.__class__.__name__}"
    return result


# ---------- 启动预热：服务起来时后台填满缓存，用户请求始终命中缓存 ----------
def _warm_once() -> None:
    from app.coldchain import service as cc
    from app.marketing import router as mk

    jobs = [
        (cc.kpi_summary, (None, None, None)), (cc.kpi_warehouse_progress, (None,)),
        (cc.kpi_ship_operate_duration_24h, (None, None)), (cc.kpi_picker_top5_24h, (None, None)),
        (cc.kpi_oms_gap, (None,)),
        (cc.pick_seed_wave_progress, (None, None, None, None)), (cc.pick_seed_task_progress, (None, None, None, None)),
        (cc.pick_seed_exception_monitor, (None, None, None, None)), (cc.pick_seed_reverse_pick_pool, (None, None, None, None)),
        (cc.process_overview, (None,)), (cc.monitor_summary, (None,)), (cc.monitor_module_stats, (None,)),
        (cc.monitor_trend_24h, (None,)), (cc.monitor_realtime_alerts, (None, 20)),
        (cc.location_regions, (None,)), (cc.location_areas, (69,)), (cc.location_cells, (121,)), (cc.location_heat, (121,)),
        (mk._overview_cached, (30,)), (mk._crm_cached, (30,)),
    ]
    for fn, args in jobs:
        for attempt in (1, 2):
            try:
                r = fn(*args)
                if not _is_mock(r):
                    break
                logger.warning("warmup %s attempt %s fell back to mock", fn.__name__, attempt)
            except Exception as exc:  # noqa: BLE001
                logger.warning("warmup %s attempt %s failed: %s", fn.__name__, attempt, str(exc)[:160])


def _is_mock(r: Any) -> bool:
    return (isinstance(r, tuple) and len(r) == 2 and r[1] in ("mock", "local")) or getattr(r, "source", None) in ("mock", "local")


def start_holo_warmup() -> None:
    """服务启动后延迟 3s 在后台预热页面默认查询（可设 HOLO_WARMUP=0 关闭；测试环境跳过）。"""
    import os
    import threading

    if not HOLO_DATABASE_URL or os.getenv("HOLO_WARMUP", "1") != "1" or "PYTEST_CURRENT_TEST" in os.environ:
        return

    def _warm() -> None:
        import time
        time.sleep(3)
        try:
            if get_holo_engine() is None:
                logger.warning("holo warmup skipped: engine unavailable")
                return
            _warm_once()
            logger.info("holo warmup done")
        except Exception as exc:  # noqa: BLE001
            logger.warning("holo warmup aborted: %s", exc)

    threading.Thread(target=_warm, name="holo-warmup", daemon=True).start()
