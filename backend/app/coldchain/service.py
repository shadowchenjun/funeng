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
from app.holo import HOLO_SCHEMA, get_holo_engine
from app.cache_holo import cached_holo

logger = logging.getLogger(__name__)


def T(table: str) -> str:
    """契约表名 → 实际 Holo 表名（schema 由 HOLO_SCHEMA 决定，BI 当前建在 public）。"""
    name = table.split(".", 1)[1] if "." in table else table
    return f'{HOLO_SCHEMA}."{name}"'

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
@cached_holo(ttl=86400)
def warehouses() -> list[dict[str, Any]]:
    conn = _holo()
    if conn is None:
        return mock.warehouses()
    try:
        rows = _run(conn, f"SELECT id, warehouse_name AS name, warehouse_code AS code FROM {T('ods_bas_warehouse')} WHERE is_delete = 0 ORDER BY id", {})
        return rows or mock.warehouses()
    except Exception as exc:  # noqa: BLE001
        _fallback("warehouses", exc)
        return mock.warehouses()
    finally:
        conn.close()


@cached_holo(ttl=86400)
def owners(warehouse_id: Optional[int] = None) -> list[dict[str, Any]]:
    """货主下拉：仅启用(state=1) 且近 30 天有发运业务的货主。
    指定仓库时按仓库过滤；不指定时取全仓近 30 天有业务的货主（按业务量排序，上限 300）。
    背景：货主主数据有 1.18 万条，全量渲染 el-select 会阻塞主线程数秒。"""
    conn = _holo()
    if conn is None:
        return mock.owners()
    p: dict[str, Any] = {}
    wh_flt = " AND so.warehouse_id = :w" if warehouse_id is not None else ""
    if warehouse_id is not None:
        p["w"] = warehouse_id
    try:
        rows = _run(conn, f"""
            SELECT o.id, o.owner_name AS name, o.owner_code AS code
            FROM {T('ods_wmsx.ods_bas_owner')} o
            JOIN (
                SELECT so.owner_id, COUNT(*) AS cnt
                FROM {T('ods_wmsx.ods_doc_oub_ship_order')} so
                WHERE so.is_delete = 0 AND so.expect_work_time >= CURRENT_DATE - INTERVAL '30 day'{wh_flt}
                GROUP BY so.owner_id
            ) agg ON agg.owner_id = o.id
            WHERE o.is_delete = 0 AND o.state = 1
            ORDER BY agg.cnt DESC LIMIT 300
        """, p)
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
        rows = _run(conn, f"SELECT id, customer_name AS name, customer_code AS code FROM {T('ods_bas_customer_code')} WHERE is_delete = 0 ORDER BY id", {})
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


@cached_holo()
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
                   SUM(CASE WHEN state = ANY(:done) THEN 1 ELSE 0 END) AS done_cnt,
                   SUM(CASE WHEN state = ANY(:undone) THEN 1 ELSE 0 END) AS undone_cnt
            FROM {T('ods_doc_oub_ship_order')} so
            WHERE 1 = 1{flt}
            GROUP BY business_id
        """, {**p, "done": list(SO_COMPLETED), "undone": list(SO_UNFINISHED)})
        dim_flt = (" AND warehouse_id = :w" if warehouse_id is not None else "") + (" AND owner_id = :o" if owner_id is not None else "")
        pending = _run(conn, f"""
            SELECT COALESCE(SUM(pending_order_count), 0) AS cnt
            FROM {T('dws_kpi_oms_pending')}
            WHERE biz_date = :d{dim_flt}
        """, {"d": d, "w": warehouse_id, "o": owner_id})
        shortage = _run(conn, f"""
            SELECT sku_code, sku_name, shortage_qty
            FROM {T('dws_kpi_oms_shortage_top10')}
            WHERE biz_date = :d{dim_flt}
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


@cached_holo()
def pick_seed_wave_progress(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    """波次进度，口径 = wmsx PickSeedValidateMonitorFacade.classifySoToWaveProgressStages：
    pickPending: ORIGIN/PARTALLOT/ALLOTED；pickWorking: PARTPICK；pickDone: PICKED（同时计入 seedPending）；
    seedWorking: PARTSEED；seedDone: SEEDED（同时计入 verifyPending）；verifyWorking: PARTBOX；
    verifyDone: BOXED/PARTDELIVER/COMPLETE。
    注：wmsx 以 IsSeedConfig 决定 PICKED 落 seedPending 还是 verifyPending，契约表无该字段，统一按需播种处理。"""
    date_from, date_to = date_from or date.today(), date_to or date_from or date.today()
    conn = _holo()
    if conn is None:
        return mock.pick_seed_wave_progress(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT so.state, so.wave_id, so.id AS so_id, COALESCE(SUM(item.qty), 0) AS units
            FROM {T('ods_wmsx.ods_doc_oub_ship_order')} so
            LEFT JOIN {T('ods_wmsx.ods_doc_oub_ship_order_item')} item ON item.ship_order_id = so.id AND item.is_delete = 0
            WHERE 1 = 1{_pick_seed_filter(p, warehouse_id, owner_id, date_from, date_to)}
            GROUP BY so.state, so.wave_id, so.id
        """, p)
        stages = {k: {"wave_count": 0, "ship_order_count": 0, "units": 0} for k in (
            "pick_pending", "pick_working", "pick_done", "seed_pending", "seed_working", "seed_done",
            "verify_pending", "verify_working", "verify_done")}

        def add(key: str, r: dict[str, Any]) -> None:
            st = stages[key]
            st["ship_order_count"] += 1
            st["units"] += float(r["units"] or 0)
            if r["wave_id"]:
                st["_w"] = st.get("_w", set()) | {r["wave_id"]}  # type: ignore[assignment]

        for r in rows:
            st = int(r["state"])
            if st in (0, 10, 19):
                add("pick_pending", r)
            elif st == 20:
                add("pick_working", r)
            elif st == 29:
                add("pick_done", r)
                add("seed_pending", r)
            elif st == 30:
                add("seed_working", r)
            elif st == 39:
                add("seed_done", r)
                add("verify_pending", r)
            elif st == 40:
                add("verify_working", r)
            elif st in (49, 50, 59, 60):
                add("verify_done", r)
        for st in stages.values():
            st["wave_count"] = len(st.pop("_w", set()))  # type: ignore[attr-defined]
        return stages, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("pick_seed_wave_progress", exc)
        return mock.pick_seed_wave_progress(warehouse_id), "mock"
    finally:
        conn.close()


@cached_holo()
def pick_seed_task_progress(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    """任务进度，口径 = wmsx taskProgress：今日发运单关联的拣货(3)/播种(4)任务，按任务状态 10初始/20作业中/30完成 分桶。"""
    date_from, date_to = date_from or date.today(), date_to or date_from or date.today()
    conn = _holo()
    if conn is None:
        return mock.pick_seed_task_progress(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT th.task_type, th.state, COUNT(DISTINCT th.id) AS task_cnt,
                   COUNT(DISTINCT th.refer_code) AS wave_cnt, COALESCE(SUM(td.fact_qty), 0) AS units
            FROM {T('ods_wmsx.ods_wms_task_header')} th
            LEFT JOIN {T('ods_wmsx.ods_wms_task_detail')} td ON td.task_id = th.id AND td.is_delete = 0
            WHERE th.is_delete = 0 AND th.task_type IN (3, 4) AND th.state IN (10, 20, 30)
              AND th.warehouse_id IN (SELECT DISTINCT so.warehouse_id FROM {T('ods_wmsx.ods_doc_oub_ship_order')} so
                                      WHERE 1 = 1{_pick_seed_filter(p, warehouse_id, owner_id, date_from, date_to)})
              AND th.refer_code IN (SELECT DISTINCT so.ship_order_code FROM {T('ods_wmsx.ods_doc_oub_ship_order')} so
                                    WHERE 1 = 1{_pick_seed_filter(p, warehouse_id, owner_id, date_from, date_to)})
            GROUP BY th.task_type, th.state
        """, p)
        out = {k: {"wave_count": 0, "ship_order_count": 0, "units": 0} for k in (
            "pick_init", "pick_working", "pick_finish", "seed_init", "seed_working", "seed_finish")}
        phase = {10: "init", 20: "working", 30: "finish"}
        for r in rows:
            key = ("pick_" if int(r["task_type"]) == 3 else "seed_") + phase[int(r["state"])]
            m = out[key]
            m["wave_count"] += int(r["wave_cnt"] or 0)
            m["ship_order_count"] += int(r["task_cnt"] or 0)
            m["units"] += float(r["units"] or 0)
        return out, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("pick_seed_task_progress", exc)
        return mock.pick_seed_task_progress(warehouse_id), "mock"
    finally:
        conn.close()


@cached_holo()
def pick_seed_exception_monitor(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.pick_seed_exception_monitor(warehouse_id), "mock"
    date_from, date_to = date_from or date.today(), date_to or date_from or date.today()
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT e.exception_type AS type_code, e.state AS state_code, COUNT(DISTINCT e.ship_order_id) AS so_cnt
            FROM {T('ods_doc_oub_ship_order_exception')} e
            JOIN {T('ods_doc_oub_ship_order')} so ON so.id = e.ship_order_id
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


@cached_holo()
def pick_seed_reverse_pick_pool(warehouse_id: Optional[int], owner_id: Optional[int], date_from: Optional[date], date_to: Optional[date]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.pick_seed_reverse_pick_pool(warehouse_id), "mock"
    date_from, date_to = date_from or date.today(), date_to or date_from or date.today()
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT ic.intercept_type AS type_code, ic.intercept_state AS state_code, COUNT(DISTINCT ic.ship_order_id) AS so_cnt
            FROM {T('ods_doc_oub_ship_order_intercept')} ic
            JOIN {T('ods_doc_oub_ship_order')} so ON so.id = ic.ship_order_id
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
        rows = _run(conn, f"""
            SELECT state, COUNT(*) AS cnt,
                   COALESCE(SUM(plan_qty), 0) AS plan_qty, COALESCE(SUM(process_qty), 0) AS process_qty,
                   SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty < 0 THEN 1 ELSE 0 END) AS under_cnt,
                   COALESCE(SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty < 0 THEN plan_qty - process_qty ELSE 0 END), 0) AS under_qty,
                   SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty > 0 THEN 1 ELSE 0 END) AS over_cnt,
                   COALESCE(SUM(CASE WHEN state IN (20,30,40) AND process_qty - plan_qty > 0 THEN process_qty - plan_qty ELSE 0 END), 0) AS over_qty
            FROM {T('ods_doc_inv_process_task')}
            WHERE is_delete = 0 AND state IN (0,10,20,30,40){(" AND warehouse_id = :w" if warehouse_id is not None else "")}
            GROUP BY state ORDER BY state
        """, {"w": warehouse_id})
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("process_task_stats", exc)
        return mock.process_overview(warehouse_id)["task_stats"], "mock"
    finally:
        conn.close()


@cached_holo()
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


@cached_holo()
def monitor_summary(warehouse_id: Optional[int]) -> tuple[dict[str, Any], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_summary(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT risk_level, COUNT(*) AS cnt FROM {T('ods_monitor_alert')}
            WHERE is_delete = 0{_alert_filter(p, warehouse_id)} GROUP BY risk_level
        """, p)
        by = {int(r["risk_level"]): int(r["cnt"]) for r in rows}
        return {"total_count": sum(by.values()), "high_count": by.get(10, 0), "mid_count": by.get(20, 0), "low_count": by.get(30, 0)}, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_summary", exc)
        return mock.monitor_summary(warehouse_id), "mock"
    finally:
        conn.close()


@cached_holo()
def monitor_module_stats(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_module_stats(warehouse_id), "mock"
    p: dict[str, Any] = {}
    try:
        rows = _run(conn, f"""
            SELECT class_code, class_name, module_code, module_name, monitor_item_code, monitor_item_name, risk_level, COUNT(*) AS count
            FROM {T('ods_monitor_alert')}
            WHERE is_delete = 0{_alert_filter(p, warehouse_id)}
            GROUP BY class_code, class_name, module_code, module_name, monitor_item_code, monitor_item_name, risk_level
        """, p)
        for r in rows:  # BI 抽取的 class_name 多为空：按 模块 → 监控项 兜底归类，避免全部落到"未知"
            r["class_name"] = r["class_name"] or r["module_name"] or r["monitor_item_name"] or "其他"
            r["class_code"] = r["class_code"] or r["module_code"] or r["monitor_item_code"] or "OTHER"
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_module_stats", exc)
        return mock.monitor_module_stats(warehouse_id), "mock"
    finally:
        conn.close()


@cached_holo()
def monitor_trend_24h(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_trend_24h(warehouse_id), "mock"
    p: dict[str, Any] = {"since": datetime.now() - timedelta(hours=24)}
    try:
        rows = _run(conn, f"""
            SELECT to_char(trigger_time, 'MM-DD HH24:00') AS hour, risk_level, COUNT(*) AS count
            FROM {T('ods_monitor_alert')}
            WHERE is_delete = 0 AND trigger_time >= :since{_alert_filter(p, warehouse_id)}
            GROUP BY 1, risk_level ORDER BY 1, risk_level
        """, p)
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_trend_24h", exc)
        return mock.monitor_trend_24h(warehouse_id), "mock"
    finally:
        conn.close()


@cached_holo()
def monitor_realtime_alerts(warehouse_id: Optional[int], limit: int) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.monitor_realtime_alerts(warehouse_id, limit), "mock"
    p: dict[str, Any] = {"limit": limit}
    try:
        rows = _run(conn, f"""
            SELECT id, class_name, module_name, monitor_item_name, risk_level, state, msg,
                   to_char(trigger_time, 'YYYY-MM-DD"T"HH24:MI:SS') AS trigger_time
            FROM {T('ods_monitor_alert')}
            WHERE is_delete = 0{_alert_filter(p, warehouse_id)}
            ORDER BY trigger_time DESC LIMIT :limit
        """, p)
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("monitor_realtime_alerts", exc)
        return mock.monitor_realtime_alerts(warehouse_id, limit), "mock"
    finally:
        conn.close()


# ---------- 仪表盘其余子接口 ----------
@cached_holo()
def kpi_warehouse_progress(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    """仓库作业进度（按业务），口径 = wmsx KpiDashboardFacade.warehouseProgress30Days 的阶段划分：
    origin=ORIGIN(0)；allottedNoWave=ALLOTED(19) 且无波次；waveCreated=ALLOTED 且有波次；
    pickingPart=PICKED(20)…deliverDone=DELIVERED(59)。
    注：wmsx 按 expect_ship_time（配送日期）取今日+明日两个窗口，契约表仅 expect_work_time，暂按作业日期今日+明日。"""
    conn = _holo()
    if conn is None:
        return mock.kpi_warehouse_progress(warehouse_id), "mock"
    try:
        d0 = date.today()
        rows = _run(conn, f"""
            SELECT business_id,
                   SUM(CASE WHEN state = 0 THEN 1 ELSE 0 END) AS origin_count,
                   SUM(CASE WHEN state = 19 AND (wave_id IS NULL OR wave_id = 0) THEN 1 ELSE 0 END) AS allotted_no_wave_count,
                   SUM(CASE WHEN state = 19 AND wave_id > 0 THEN 1 ELSE 0 END) AS wave_created_count,
                   SUM(CASE WHEN state = 20 THEN 1 ELSE 0 END) AS picking_part_count,
                   SUM(CASE WHEN state = 29 THEN 1 ELSE 0 END) AS picking_done_count,
                   SUM(CASE WHEN state = 30 THEN 1 ELSE 0 END) AS seeding_part_count,
                   SUM(CASE WHEN state = 39 THEN 1 ELSE 0 END) AS seeding_done_count,
                   SUM(CASE WHEN state = 40 THEN 1 ELSE 0 END) AS boxing_part_count,
                   SUM(CASE WHEN state = 49 THEN 1 ELSE 0 END) AS boxing_done_count,
                   SUM(CASE WHEN state = 50 THEN 1 ELSE 0 END) AS deliver_part_count,
                   SUM(CASE WHEN state IN (59, 60) THEN 1 ELSE 0 END) AS deliver_done_count
            FROM {T('ods_wmsx.ods_doc_oub_ship_order')} so
            WHERE is_delete = 0 AND expect_work_time >= :d0 AND expect_work_time < :d2
              {("AND warehouse_id = :w" if warehouse_id is not None else "")}
            GROUP BY business_id ORDER BY business_id
        """, {"d0": datetime.combine(d0, datetime.min.time()), "d2": datetime.combine(d0 + timedelta(days=2), datetime.min.time()), "w": warehouse_id})
        return [{k: int(v or 0) if k != "business_id" else int(v) for k, v in r.items()} for r in rows], "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("kpi_warehouse_progress", exc)
        return mock.kpi_warehouse_progress(warehouse_id), "mock"
    finally:
        conn.close()


def _kpi_task_rows(warehouse_id: Optional[int], owner_id: Optional[int], start: datetime, end: datetime, task_types: tuple[int, ...]) -> tuple[list[dict[str, Any]], str]:
    """今日拣货/播种任务按 节点/小时/操作人 聚合件数（口径 = KpiDashboardFacade.shipOperateDuration24h 的任务部分）。"""
    conn = _holo()
    if conn is None:
        return [], "mock"
    p: dict[str, Any] = {"start": start, "end": end, "types": list(task_types)}
    flt = ""
    if warehouse_id is not None:
        p["w"] = warehouse_id
        flt += " AND th.warehouse_id = :w"
    if owner_id is not None:
        p["o"] = owner_id
        flt += " AND th.owner_id = :o"
    try:
        rows = _run(conn, f"""
            SELECT COALESCE(NULLIF(th.claim_by, ''), th.update_by, '未知') AS user_name,
                   CASE th.task_type WHEN 3 THEN 'PICK' ELSE 'SEED' END AS node,
                   EXTRACT(HOUR FROM th.update_time)::int AS hour,
                   COALESCE(SUM(td.fact_qty), 0) AS units,
                   CASE th.task_type WHEN 3 THEN w.pick_operate_type ELSE w.seed_operate_type END AS operate_type
            FROM {T('ods_wmsx.ods_wms_task_header')} th
            LEFT JOIN {T('ods_wmsx.ods_wms_task_detail')} td ON td.task_id = th.id AND td.is_delete = 0
            LEFT JOIN {T('ods_wmsx.ods_doc_oub_wave')} w ON w.wave_code = th.refer_code AND w.is_delete = 0
            WHERE th.is_delete = 0 AND th.task_type = ANY(:types) AND th.update_time >= :start AND th.update_time < :end{flt}
            GROUP BY 1, 2, 3, 5
        """, p)
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("kpi_task_rows", exc)
        return [], "mock"
    finally:
        conn.close()


@cached_holo()
def kpi_ship_operate_duration_24h(warehouse_id: Optional[int], owner_id: Optional[int] = None) -> tuple[list[dict[str, Any]], str]:
    start, end = _today_range()
    rows, source = _kpi_task_rows(warehouse_id, owner_id, start, end, (3, 4))
    return (rows, "holo") if source == "holo" else (mock.kpi_ship_operate_duration_24h(warehouse_id), "mock")


@cached_holo()
def kpi_picker_top5_24h(warehouse_id: Optional[int], owner_id: Optional[int] = None) -> tuple[list[dict[str, Any]], str]:
    start, end = _today_range()
    rows, source = _kpi_task_rows(warehouse_id, owner_id, start, end, (3, 4))
    return (rows, "holo") if source == "holo" else (mock.kpi_picker_top5_24h(warehouse_id), "mock")


@cached_holo()
def kpi_oms_gap(warehouse_id: Optional[int]) -> tuple[dict[str, Any], str]:
    """OMS 缺口 Top10 / 未下传数（DWS 表，BI 尚未灌数时返回 0）。
    注：契约 DWS 未单列 selectNotDownCount，暂以 pending_order_count 代替，待 BI 补列。"""
    conn = _holo()
    if conn is None:
        return mock.kpi_oms_gap(warehouse_id), "mock"
    d = date.today()
    flt = " AND warehouse_id = :w" if warehouse_id is not None else ""
    try:
        gap = _run(conn, f"""
            SELECT sku_code, sku_name, shortage_qty AS gap_qty FROM {T('dws_wmsx.dws_kpi_oms_shortage_top10')}
            WHERE biz_date = :d{flt} ORDER BY rank_no
        """, {"d": d, "w": warehouse_id})
        pend = _run(conn, f"""
            SELECT COALESCE(SUM(pending_order_count), 0) AS cnt FROM {T('dws_wmsx.dws_kpi_oms_pending')}
            WHERE biz_date = :d{flt}
        """, {"d": d, "w": warehouse_id})
        return {"goods_gap": [{**g, "gap_qty": float(g["gap_qty"] or 0)} for g in gap],
                "not_down_count": int(pend[0]["cnt"]) if pend else 0}, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("kpi_oms_gap", exc)
        return mock.kpi_oms_gap(warehouse_id), "mock"
    finally:
        conn.close()


# ---------- 加工看板其余统计（口径 = DocInvProcessTaskMapper.xml） ----------
def _process_extra(warehouse_id: Optional[int]) -> dict[str, Any]:
    conn = _holo()
    if conn is None:
        return {}
    w = " AND warehouse_id = :w" if warehouse_id is not None else ""
    p = {"w": warehouse_id}
    try:
        split = _run(conn, f"""
            SELECT state, COUNT(*) AS cnt, COALESCE(SUM(plan_qty), 0) AS plan_qty, COALESCE(SUM(dismounted_qty), 0) AS dismounted_qty,
                   SUM(CASE WHEN state IN (20,30,40) AND dismounted_qty <> plan_qty THEN 1 ELSE 0 END) AS diff_cnt,
                   COALESCE(SUM(CASE WHEN state IN (20,30,40) AND dismounted_qty <> plan_qty THEN dismounted_qty - plan_qty ELSE 0 END), 0) AS diff_qty
            FROM {T('ods_wmsx.ods_doc_inv_process_task')} WHERE is_delete = 0 AND state != -1{w}
            GROUP BY state ORDER BY state
        """, p)
        zones = _run(conn, f"""
            SELECT temperature_zone,
                   SUM(CASE WHEN state = 0 THEN 1 ELSE 0 END) AS origin_count, SUM(CASE WHEN state = 10 THEN 1 ELSE 0 END) AS processing_count,
                   SUM(CASE WHEN state = 20 THEN 1 ELSE 0 END) AS processed_count, SUM(CASE WHEN state = 30 THEN 1 ELSE 0 END) AS putting_count,
                   SUM(CASE WHEN state = 40 THEN 1 ELSE 0 END) AS finish_count
            FROM {T('ods_wmsx.ods_doc_inv_process_task')} WHERE is_delete = 0 AND state != -1{w}
            GROUP BY temperature_zone ORDER BY temperature_zone
        """, p)
        trend = _run(conn, f"""
            SELECT (op.create_time)::date AS stat_date,
                   SUM(CASE WHEN tk.process_type IN (1, 2) THEN 1 ELSE 0 END) AS process_task_count,
                   SUM(CASE WHEN tk.process_type = 3 THEN 1 ELSE 0 END) AS dismount_task_count,
                   SUM(CASE WHEN tk.process_type IN (1, 2) THEN COALESCE(oi.operate_qty, 0) ELSE 0 END) AS process_task_qty,
                   SUM(CASE WHEN tk.process_type = 3 THEN COALESCE(oi.operate_qty, 0) ELSE 0 END) AS dismount_task_qty
            FROM {T('ods_wmsx.ods_doc_inv_process_operation')} op
            JOIN {T('ods_wmsx.ods_doc_inv_process_task')} tk ON tk.id = op.task_id
            LEFT JOIN {T('ods_wmsx.ods_doc_inv_process_operation_item')} oi ON oi.operation_id = op.id AND oi.is_delete = 0
            WHERE op.is_delete = 0 AND op.state = 20 AND op.create_time >= CURRENT_DATE - INTERVAL '6 day'{w.replace("warehouse_id", "tk.warehouse_id")}
            GROUP BY 1 ORDER BY 1
        """, p)
        operators = _run(conn, f"""
            SELECT COALESCE(op.operation_user::text, '未知') AS user_name, COUNT(DISTINCT op.id) AS task_count, COALESCE(SUM(oi.operate_qty), 0) AS qty
            FROM {T('ods_wmsx.ods_doc_inv_process_operation')} op
            LEFT JOIN {T('ods_wmsx.ods_doc_inv_process_operation_item')} oi ON oi.operation_id = op.id AND oi.is_delete = 0
            WHERE op.is_delete = 0 AND op.state = 20 AND op.create_time >= CURRENT_DATE - INTERVAL '6 day'{w.replace("warehouse_id", "tk.warehouse_id").replace("tk.", "op.")}
            GROUP BY 1 ORDER BY qty DESC LIMIT 10
        """, p)
        for r in split:
            for k in ("plan_qty", "dismounted_qty", "diff_qty"):
                r[k] = float(r[k] or 0)
        for r in trend:
            r["stat_date"] = r["stat_date"].isoformat()
            r["process_task_qty"], r["dismount_task_qty"] = float(r["process_task_qty"] or 0), float(r["dismount_task_qty"] or 0)
        for r in operators:
            r["qty"] = float(r["qty"] or 0)
        return {"split_task_stats": split, "temperature_zone_stats": zones, "weekly_trend": trend, "operator_stats": operators}
    except Exception as exc:  # noqa: BLE001
        _fallback("process_extra", exc)
        return {}
    finally:
        conn.close()


def process_overview(warehouse_id: Optional[int]) -> tuple[dict[str, Any], str]:
    data, source = mock.process_overview(warehouse_id), "mock"
    stats, src = process_task_stats(warehouse_id)
    if src == "holo":
        data["task_stats"] = stats
        data.update(_process_extra(warehouse_id))
        return data, "holo"
    return data, source


# ---------- 库位热力图 ----------
@cached_holo()
def location_regions(warehouse_id: Optional[int]) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.location_regions(warehouse_id), "mock"
    try:
        rows = _run(conn, f"""
            SELECT id, COALESCE(region_desc, region_code) AS name, warehouse_id
            FROM {T('ods_wmsx.ods_bas_stock_region')} WHERE is_delete = 0{(" AND warehouse_id = :w" if warehouse_id is not None else "")}
            ORDER BY id
        """, {"w": warehouse_id})
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("location_regions", exc)
        return mock.location_regions(warehouse_id), "mock"
    finally:
        conn.close()


@cached_holo()
def location_areas(region_id: int) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.location_areas(region_id), "mock"
    try:
        rows = _run(conn, f"""
            SELECT id, COALESCE(area_desc, area_code) AS name, stock_region_id AS region_id
            FROM {T('ods_wmsx.ods_bas_stock_area')} WHERE is_delete = 0 AND stock_region_id = :r ORDER BY id
        """, {"r": region_id})
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("location_areas", exc)
        return mock.location_areas(region_id), "mock"
    finally:
        conn.close()


@cached_holo()
def location_cells(area_id: int) -> tuple[list[dict[str, Any]], str]:
    conn = _holo()
    if conn is None:
        return mock.location_cells(area_id), "mock"
    try:
        rows = _run(conn, f"""
            SELECT id, location_code AS code, aisle_code AS aisle, line_code AS line, floor_code AS floor, state
            FROM {T('ods_wmsx.ods_bas_stock_location')} WHERE is_delete = 0 AND stock_area_id = :a
            ORDER BY aisle_code, line_code, floor_code, id
        """, {"a": area_id})
        return rows, "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("location_cells", exc)
        return mock.location_cells(area_id), "mock"
    finally:
        conn.close()


@cached_holo()
def location_heat(area_id: int) -> tuple[list[dict[str, Any]], str]:
    """热力值：最新快照库存量 + 拣货频次合计（按库位）。"""
    conn = _holo()
    if conn is None:
        return mock.location_heat(area_id), "mock"
    try:
        rows = _run(conn, f"""
            SELECT l.id AS location_id,
                   COALESCE((SELECT s.qty_total FROM {T('dws_wmsx.dws_inv_location_stock_snap')} s
                             WHERE s.location_id = l.id ORDER BY s.snap_time DESC LIMIT 1), 0) AS qty_total,
                   COALESCE((SELECT SUM(f.pick_frequency) FROM {T('ods_wmsx.ods_inv_location_pick_frequency_day')} f
                             WHERE f.location_id = l.id AND f.is_delete = 0), 0) AS pick_frequency
            FROM {T('ods_wmsx.ods_bas_stock_location')} l
            WHERE l.is_delete = 0 AND l.stock_area_id = :a
        """, {"a": area_id})
        return [{"location_id": r["location_id"], "qty_total": float(r["qty_total"] or 0), "pick_frequency": float(r["pick_frequency"] or 0)} for r in rows], "holo"
    except Exception as exc:  # noqa: BLE001
        _fallback("location_heat", exc)
        return mock.location_heat(area_id), "mock"
    finally:
        conn.close()
