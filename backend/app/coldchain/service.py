"""冷链看板数据服务：优先查 Hologres（BI 抽数契约表），不可用/未落表时回退契约 mock。

Holo SQL 直接复用 wmsx 源码 Mapper 的聚合逻辑（口径出处见
docs/plans/2026-12-14-wmsx-bi-holo-data-contract.md §4）。
"""
import logging
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.coldchain import mock
from app.holo import get_holo_engine

logger = logging.getLogger(__name__)

# wmsx SOStateEnum（wmsx-outbound DocOubShipOrder.state），与源码枚举数值一致
SO_DELIVERED = 59
SO_COMPLETE = 60
SO_UNFINISHED = (0, 10, 19, 20, 29, 30, 39, 40, 49, 50)
SO_COMPLETED = (SO_DELIVERED, SO_COMPLETE)


def _today_range() -> tuple[datetime, datetime]:
    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


def _holo() -> Optional[Connection]:
    engine = get_holo_engine()
    if engine is None:
        return None
    return engine.connect()


def _run(conn: Connection, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(text(sql), params).mappings()]


def _fallback(name: str, exc: Exception) -> None:
    logger.info("coldchain/%s 查询 Holo 失败，回退 mock: %s", name, exc)


# ---------- 维度 ----------
def warehouses() -> list[dict[str, Any]]:
    conn = _holo()
    if conn is None:
        return mock.warehouses()
    try:
        rows = _run(conn, "SELECT id, warehouse_name AS name, warehouse_code AS code FROM ods_wmsx.ods_bas_warehouse WHERE is_delete = 0 ORDER BY id", {})
        return rows or mock.warehouses()
    except Exception as exc:  # noqa: BLE001
        _fallback("warehouses", exc)
        return mock.warehouses()
    finally:
        conn.close()


def owners() -> list[dict[str, Any]]:
    conn = _holo()
    if conn is None:
        return mock.owners()
    try:
        rows = _run(conn, "SELECT id, owner_name AS name, owner_code AS code FROM ods_wmsx.ods_bas_owner WHERE is_delete = 0 ORDER BY id", {})
        return rows or mock.owners()
    except Exception as exc:  # noqa: BLE001
        _fallback("owners", exc)
        return mock.owners()
    finally:
        conn.close()


def channels() -> list[dict[str, Any]]:
    conn = _holo()
    if conn is None:
        return mock.channels()
    try:
        rows = _run(conn, "SELECT id, customer_name AS name, customer_code AS code FROM ods_wmsx.ods_bas_customer_code WHERE is_delete = 0 ORDER BY id", {})
        return rows or mock.channels()
    except Exception as exc:  # noqa: BLE001
        _fallback("channels", exc)
        return mock.channels()
    finally:
        conn.close()


# ---------- 仪表盘 ----------
def _so_filter(params: dict[str, Any], warehouse_id: Optional[int], owner_id: Optional[int], biz_date: Optional[date]) -> str:
    params.update({"warehouse_id": warehouse_id, "owner_id": owner_id})
    sql = " AND so.is_delete = 0"
    if warehouse_id is not None:
        sql += " AND so.warehouse_id = :warehouse_id"
    if owner_id is not None:
        sql += " AND so.owner_id = :owner_id"
    if biz_date is not None:
        params["biz_start"], params["biz_end"] = datetime.combine(biz_date, datetime.min.time()), datetime.combine(biz_date + timedelta(days=1), datetime.min.time())
        sql += " AND so.expect_work_time >= :biz_start AND so.expect_work_time < :biz_end"
    return sql


def kpi_summary(warehouse_id: Optional[int], owner_id: Optional[int], biz_date: Optional[date]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.kpi_summary(warehouse_id, biz_date), "mock"
    try:
        p: dict[str, Any] = {}
        d = date.today() if biz_date is None else biz_date
        flt = _so_filter(p, warehouse_id, owner_id, d)
        rows = _run(conn, f"""
            SELECT business_id,
                   SUM(CASE WHEN state IN :done THEN 1 ELSE 0 END) AS done_cnt,
                   SUM(CASE WHEN state IN :undone THEN 1 ELSE 0 END) AS undone_cnt
            FROM ods_wmsx.ods_doc_oub_ship_order so
            WHERE 1 = 1{flt}
            GROUP BY business_id
        """, {**p, "done": SO_COMPLETED, "undone": SO_UNFINISHED})
        pending = _run(conn, """
            SELECT COALESCE(SUM(pending_order_count), 0) AS cnt
            FROM dws_wmsx.dws_kpi_oms_pending
            WHERE biz_date = :d AND (:w IS NULL OR warehouse_id = :w) AND (:o IS NULL OR owner_id = :o)
        """, {"d": d, "w": warehouse_id, "o": owner_id})
        shortage = _run(conn, """
            SELECT sku_code, sku_name, shortage_qty
            FROM dws_wmsx.dws_kpi_oms_shortage_top10
            WHERE biz_date = :d AND (:w IS NULL OR warehouse_id = :w) AND (:o IS NULL OR owner_id = :o)
            ORDER BY rank_no
        """, {"d": d, "w": warehouse_id, "o": owner_id})
        return {
            "oms_pending_order_count": int(pending[0]["cnt"]) if pending else 0,
            "oms_shortage_top10": shortage,
            "wms_pending_unsent_order_count": sum(int(r["undone_cnt"] or 0) for r in rows if r["business_id"] is None),
            "today_completed_order_count_by_biz": {str(r["business_id"]): int(r["done_cnt"] or 0) for r in rows},
            "today_unfinished_order_count_by_biz": {str(r["business_id"]): int(r["undone_cnt"] or 0) for r in rows},
        }, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("kpi_summary", exc)
        return mock.kpi_summary(warehouse_id, biz_date), "mock"
    finally:
        conn.close()


# ---------- 拣播校 ----------
def _pick_seed_filter(p: dict[str, Any], warehouse_id: Optional[int], owner_id: Optional[int],
                      date_from: Optional[date], date_to: Optional[date]) -> str:
    sql = " AND so.is_delete = 0"
    if warehouse_id is not None:
        p["w"] = warehouse_id
        sql += " AND so.warehouse_id = :w"
    if owner_id is not None:
        p["o"] = owner_id
        sql += " AND so.owner_id = :o"
    if date_from is not None:
        p["df"] = datetime.combine(date_from, datetime.min.time())
        sql += " AND so.expect_work_time >= :df"
    if date_to is not None:
        p["dt"] = datetime.combine(date_to + timedelta(days=1), datetime.min.time())
        sql += " AND so.expect_work_time < :dt"
    return sql


# 拣/播/校 三阶段各自的状态区间：(初始/部分, 进行中完成态, 下一阶段)
_PICK_STATES, _SEED_STATES, _VERIFY_STATES = ((0, 10, 19, 20, 29), (30, 39), (40, 49, 50, 59, 60))


def _stage_map(rows: list[dict[str, Any]], states: tuple[int, ...]) -> dict[str, dict[str, Any]]:
    """按 wmsx stage 语义把 state 分桶为 pending / working / done。"""
    out = {k: {"wave_count": 0, "ship_order_count": 0, "units": 0} for k in ("pending", "working", "done")}
    for r in rows:
        st = int(r["state"])
        key = "pending" if st in states[:2] else "working" if st in states[2:3] else "done"
        out[key]["wave_count"] += int(r["wave_cnt"] or 0)
        out[key]["ship_order_count"] += int(r["so_cnt"] or 0)
        out[key]["units"] += float(r["units"] or 0)
    return out


def pick_seed_wave_progress(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.pick_seed_wave_progress(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT so.state, COUNT(DISTINCT so.wave_id) AS wave_cnt, COUNT(DISTINCT so.id) AS so_cnt, SUM(item.qty) AS units
            FROM ods_wmsx.ods_doc_oub_ship_order so
            LEFT JOIN ods_wmsx.ods_doc_oub_ship_order_item item ON item.ship_order_id = so.id AND item.is_delete = 0
            WHERE 1 = 1{_pick_seed_filter(p, warehouse_id, owner_id, date_from, date_to)}
            GROUP BY so.state
        """, p)
        pick, seed, verify = (_stage_map(rows, s) for s in (_PICK_STATES, _SEED_STATES, _VERIFY_STATES))
        return {
            "pick_pending": pick["pending"], "pick_working": pick["working"], "pick_done": pick["done"],
            "seed_pending": seed["pending"], "seed_working": seed["working"], "seed_done": seed["done"],
            "verify_pending": verify["pending"], "verify_working": verify["working"], "verify_done": verify["done"],
        }, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("pick_seed_wave_progress", exc)
        return mock.pick_seed_wave_progress(warehouse_id), "mock"
    finally:
        conn.close()


def pick_seed_exception_monitor(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.pick_seed_exception_monitor(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT e.exception_type AS type_code, e.state AS state_code, COUNT(DISTINCT e.ship_order_id) AS so_cnt
            FROM ods_wmsx.ods_doc_oub_ship_order_exception e
            JOIN ods_wmsx.ods_doc_oub_ship_order so ON so.id = e.ship_order_id
            WHERE e.is_delete = 0 AND e.state IN (0, 1){_pick_seed_filter(p, warehouse_id, owner_id, date_from, date_to)}
            GROUP BY e.exception_type, e.state
        """, p)
        by_type: dict[int, dict[str, Any]] = {}
        for r in rows:
            t = by_type.setdefault(int(r["type_code"]), {"type_code": int(r["type_code"]), "type_name": f"异常类型{r['type_code']}",
                                                         "unprocessed_count": 0, "processed_count": 0})
            t["processed_count" if int(r["state_code"]) == 1 else "unprocessed_count"] += int(r["so_cnt"] or 0)
        types = list(by_type.values())
        un = sum(t["unprocessed_count"] for t in types)
        done = sum(t["processed_count"] for t in types)
        total = max(un + done, 1)
        return {"unprocessed_count": un, "processed_count": done, "unprocessed_ratio": round(un / total, 4),
                "processed_ratio": round(done / total, 4), "type_list": types}, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("pick_seed_exception_monitor", exc)
        return mock.pick_seed_exception_monitor(warehouse_id), "mock"
    finally:
        conn.close()


def pick_seed_reverse_pick_pool(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.pick_seed_reverse_pick_pool(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT ic.intercept_type AS type_code, ic.intercept_state AS state_code, COUNT(DISTINCT ic.ship_order_id) AS so_cnt
            FROM ods_wmsx.ods_doc_oub_ship_order_intercept ic
            JOIN ods_wmsx.ods_doc_oub_ship_order so ON so.id = ic.ship_order_id
            WHERE ic.is_delete = 0 AND ic.intercept_type != 0{_pick_seed_filter(p, warehouse_id, owner_id, date_from, date_to)}
            GROUP BY ic.intercept_type, ic.intercept_state
        """, p)
        by_type: dict[int, dict[str, Any]] = {}
        for r in rows:
            t = by_type.setdefault(int(r["type_code"]), {"type_code": int(r["type_code"]), "type_name": f"拦截类型{r['type_code']}", "state_list": []})
            t["state_list"].append({"state_code": int(r["state_code"]), "state_name": f"状态{r['state_code']}", "ship_order_count": int(r["so_cnt"] or 0)})
        return {"type_list": list(by_type.values())}, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("pick_seed_reverse_pick_pool", exc)
        return mock.pick_seed_reverse_pick_pool(warehouse_id), "mock"
    finally:
        conn.close()


# ---------- 加工看板 ----------
def process_task_stats(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.process_overview(warehouse_id)["task_stats"], "mock"
    try:
        rows = _run(conn, """
            SELECT state, COUNT(*) AS cnt,
                   COALESCE(SUM(plan_qty), 0) AS plan_qty, COALESCE(SUM(process_qty), 0) AS process_qty,
                   SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty < 0 THEN 1 ELSE 0 END) AS under_cnt,
                   COALESCE(SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty < 0 THEN plan_qty - process_qty ELSE 0 END), 0) AS under_qty,
                   SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty > 0 THEN 1 ELSE 0 END) AS over_cnt,
                   COALESCE(SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty > 0 THEN process_qty - plan_qty ELSE 0 END), 0) AS over_qty
            FROM ods_wmsx.ods_doc_inv_process_task
            WHERE is_delete = 0 AND state IN (0,10,20,30,40) AND (:w IS NULL OR warehouse_id = :w)
            GROUP BY state ORDER BY state
        """, {"w": warehouse_id})
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("process_task_stats", exc)
        return mock.process_overview(warehouse_id)["task_stats"], "mock"
    finally:
        conn.close()


def process_overview(warehouse_id: Optional[int]) -> tuple[dict[str, Any], str]:
    data = mock.process_overview(warehouse_id)
    stats, source = process_task_stats(warehouse_id)
    if source == "holo":
        data["task_stats"] = stats
    return data, source


# ---------- 监控看板 ----------
def _alert_filter(p: dict[str, Any], warehouse_id: Optional[int]) -> str:
    if warehouse_id is None:
        return ""
    p["w"] = warehouse_id
    return " AND warehouse_id = :w"


def monitor_summary(warehouse_id: Optional[int]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_summary(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT risk_level, COUNT(*) AS cnt FROM ods_wmsx.ods_monitor_alert
            WHERE is_delete = 0{_alert_filter(p, warehouse_id)} GROUP BY risk_level
        """, p)
        by = {int(r["risk_level"]): int(r["cnt"]) for r in rows}
        return {"total_count": sum(by.values()), "high_count": by.get(10, 0), "mid_count": by.get(20, 0), "low_count": by.get(30, 0)}, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_summary", exc)
        return mock.monitor_summary(warehouse_id), "mock"
    finally:
        conn.close()


def monitor_module_stats(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_module_stats(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT class_code, class_name, module_code, module_name, monitor_item_code, monitor_item_name, risk_level, COUNT(*) AS count
            FROM ods_wmsx.ods_monitor_alert
            WHERE is_delete = 0{_alert_filter(p, warehouse_id)}
            GROUP BY class_code, class_name, module_code, module_name, monitor_item_code, monitor_item_name, risk_level
        """, p)
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_module_stats", exc)
        return mock.monitor_module_stats(warehouse_id), "mock"
    finally:
        conn.close()


def monitor_trend_24h(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_trend_24h(warehouse_id), "mock"
    p: dict[str, Any] = {"since": datetime.now() - timedelta(hours=24)}
    try:
        rows = _run(conn, f"""
            SELECT to_char(trigger_time, 'MM-DD HH24:00') AS hour, risk_level, COUNT(*) AS count
            FROM ods_wmsx.ods_monitor_alert
            WHERE is_delete = 0 AND trigger_time >= :since{_alert_filter(p, warehouse_id)}
            GROUP BY 1, risk_level ORDER BY 1, risk_level
        """, p)
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_trend_24h", exc)
        return mock.monitor_trend_24h(warehouse_id), "mock"
    finally:
        conn.close()


def monitor_realtime_alerts(warehouse_id: Optional[int], limit: int) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_realtime_alerts(warehouse_id, limit), "mock"
    p: dict[str, Any] = {"limit": limit}
    try:
        rows = _run(conn, f"""
            SELECT id, class_name, module_name, monitor_item_name, risk_level, state, msg,
                   to_char(trigger_time, 'YYYY-MM-DD"T"HH24:MI:SS') AS trigger_time
            FROM ods_wmsx.ods_monitor_alert
            WHERE is_delete = 0{_alert_filter(p, warehouse_id)}
            ORDER BY trigger_time DESC LIMIT :limit
        """, p)
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_realtime_alerts", exc)
        return mock.monitor_realtime_alerts(warehouse_id, limit), "mock"
    finally:
        conn.close()


# ---------- 库位热力图（Holo 实现待 BI 落表后补，先 mock） ----------
def location_regions(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    return mock.location_regions(warehouse_id), "mock"


def location_areas(region_id: int) -> tuple[list[dict[str, Any]], str]:
    return mock.location_areas(region_id), "mock"


def location_cells(area_id: int) -> tuple[list[dict[str, Any]], str]:
    return mock.location_cells(area_id), "mock"


def location_heat(area_id: int) -> tuple[list[dict[str, Any]], str]:
    return mock.location_heat(area_id), "mock"


# ---------- 其余 KPI 子接口（Holo 实现待 BI 落表后补，先 mock） ----------
def kpi_warehouse_progress(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    return mock.kpi_warehouse_progress(warehouse_id), "mock"


def kpi_ship_operate_duration_24h(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    return mock.kpi_ship_operate_duration_24h(warehouse_id), "mock"


def kpi_picker_top5_24h(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    return mock.kpi_picker_top5_24h(warehouse_id), "mock"


def kpi_oms_gap(warehouse_id: Optional[int]) -> tuple[dict[str, Any], str]:
    return mock.kpi_oms_gap(warehouse_id), "mock"


def pick_seed_task_progress(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    return mock.pick_seed_task_progress(warehouse_id), "mock"
