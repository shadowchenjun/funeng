"""契约形态 mock 数据：Holo 落表前供前端联调，数值仅用于展示结构，不代表业务口径。"""
import random
from datetime import date, datetime, timedelta
from typing import Any, Optional

RISK_LEVELS = (10, 20, 30)
CLASSES = ("商品", "入库", "库内", "加工", "出库", "调拨", "库存")
NODES = ("PICK", "SEED", "VALIDATE", "BOX", "DELIVER")
USERS = ("张伟", "王芳", "李娜", "刘强", "陈静", "赵磊", "未知")


def _rng(seed: str) -> random.Random:
    return random.Random(hash(seed) & 0xFFFFFFFF)


def warehouses() -> list[dict[str, Any]]:
    return [
        {"id": 1, "name": "北京冷链仓", "code": "WH-BJ"},
        {"id": 2, "name": "上海冷链仓", "code": "WH-SH"},
        {"id": 3, "name": "广州冷链仓", "code": "WH-GZ"},
    ]


def owners() -> list[dict[str, Any]]:
    return [
        {"id": 1, "name": "本来生活", "code": "BL"},
        {"id": 2, "name": "来福商城", "code": "LF"},
    ]


def channels() -> list[dict[str, Any]]:
    return [{"id": i, "name": n, "code": f"CH-0{i}"} for i, n in enumerate(("APP", "小程序", "天猫", "京东", "企业购"), start=1)]


def kpi_summary(warehouse_id: Optional[int], biz_date: Optional[date]) -> dict[str, Any]:
    r = _rng(f"sum-{warehouse_id}-{biz_date}")
    return {
        "oms_pending_order_count": r.randint(800, 2400),
        "oms_shortage_top10": [
            {"sku_code": f"P{100000 + i}", "sku_name": f"冷链商品{i}", "shortage_qty": r.randint(20, 400)}
            for i in range(1, 11)
        ],
        "wms_pending_unsent_order_count": r.randint(300, 1500),
        "today_completed_order_count_by_biz": {str(b): r.randint(500, 5000) for b in (1, 2, 3, 4)},
        "today_unfinished_order_count_by_biz": {str(b): r.randint(100, 1200) for b in (1, 2, 3, 4)},
    }


def kpi_warehouse_progress(warehouse_id: Optional[int]) -> list[dict[str, Any]]:
    r = _rng(f"prog-{warehouse_id}")
    rows = []
    for b in (1, 2, 3, 4):
        origin = r.randint(2000, 9000)
        rows.append({
            "business_id": b,
            "origin_count": origin,
            "allotted_no_wave_count": int(origin * 0.08),
            "wave_created_count": int(origin * 0.25),
            "picking_part_count": int(origin * 0.18),
            "picking_done_count": int(origin * 0.22),
            "seeding_part_count": int(origin * 0.1),
            "seeding_done_count": int(origin * 0.15),
            "boxing_part_count": int(origin * 0.05),
            "boxing_done_count": int(origin * 0.08),
            "deliver_part_count": int(origin * 0.02),
            "deliver_done_count": int(origin * 0.02),
        })
    return rows


def _hour_user_rows(seed: str, nodes: tuple[str, ...], with_operate_type: bool) -> list[dict[str, Any]]:
    r = _rng(seed)
    rows = []
    for node in nodes:
        for hour in range(0, 24):
            for _ in range(r.randint(1, 3)):
                rows.append({
                    "user_name": r.choice(USERS),
                    "node": node,
                    "operate_type": r.choice((1, 2)) if with_operate_type else None,
                    "hour": hour,
                    "units": r.randint(50, 900),
                })
    return rows


def kpi_ship_operate_duration_24h(warehouse_id: Optional[int]) -> list[dict[str, Any]]:
    return _hour_user_rows(f"dur-{warehouse_id}", NODES, True)


def kpi_picker_top5_24h(warehouse_id: Optional[int]) -> list[dict[str, Any]]:
    return _hour_user_rows(f"top5-{warehouse_id}", ("PICK", "SEED", "VALIDATE"), False)


def kpi_oms_gap(warehouse_id: Optional[int]) -> dict[str, Any]:
    r = _rng(f"gap-{warehouse_id}")
    return {
        "goods_gap": [{"sku_code": f"P{200000 + i}", "sku_name": f"缺口商品{i}", "gap_qty": r.randint(10, 300)} for i in range(1, 6)],
        "not_down_count": r.randint(50, 600),
    }


def _stage(r: random.Random) -> dict[str, Any]:
    return {"wave_count": r.randint(5, 60), "ship_order_count": r.randint(200, 3000), "units": r.randint(1000, 20000)}


def pick_seed_wave_progress(warehouse_id: Optional[int]) -> dict[str, Any]:
    r = _rng(f"wave-{warehouse_id}")
    return {k: _stage(r) for k in ("pick_pending", "pick_working", "pick_done", "seed_pending", "seed_working", "seed_done", "verify_pending", "verify_working", "verify_done")}


def pick_seed_task_progress(warehouse_id: Optional[int]) -> dict[str, Any]:
    r = _rng(f"task-{warehouse_id}")
    return {k: _stage(r) for k in ("pick_init", "pick_working", "pick_finish", "seed_init", "seed_working", "seed_finish")}


def pick_seed_exception_monitor(warehouse_id: Optional[int]) -> dict[str, Any]:
    r = _rng(f"exc-{warehouse_id}")
    types = []
    total_un = total_p = 0
    for code, name in enumerate(("缺货", "错拣", "残损", "地址异常", "超时"), start=1):
        un, p = r.randint(5, 80), r.randint(10, 150)
        total_un += un
        total_p += p
        types.append({"type_code": code, "type_name": name, "unprocessed_count": un, "processed_count": p})
    total = max(total_un + total_p, 1)
    return {
        "unprocessed_count": total_un,
        "processed_count": total_p,
        "unprocessed_ratio": round(total_un / total, 4),
        "processed_ratio": round(total_p / total, 4),
        "type_list": types,
    }


def pick_seed_reverse_pick_pool(warehouse_id: Optional[int]) -> dict[str, Any]:
    r = _rng(f"rev-{warehouse_id}")
    return {
        "type_list": [
            {
                "type_code": code,
                "type_name": name,
                "state_list": [
                    {"state_code": s, "state_name": f"{name}-状态{s}", "ship_order_count": r.randint(1, 40)}
                    for s in (1, 2)
                ],
            }
            for code, name in enumerate(("客户拦截", "库存拦截", "风控拦截"), start=1)
        ]
    }


def process_overview(warehouse_id: Optional[int]) -> dict[str, Any]:
    r = _rng(f"proc-{warehouse_id}")
    task_stats = []
    for state in (0, 10, 20, 30, 40):
        cnt = r.randint(10, 120)
        plan = cnt * r.randint(20, 80)
        proc = int(plan * r.uniform(0.6, 1.15))
        under = int(cnt * r.uniform(0, 0.2))
        over = int(cnt * r.uniform(0, 0.15))
        task_stats.append({
            "state": state, "cnt": cnt, "plan_qty": plan, "process_qty": proc,
            "under_cnt": under, "under_qty": under * 5, "over_cnt": over, "over_qty": over * 3,
        })
    split = [
        {"state": s, "cnt": r.randint(5, 40), "plan_qty": r.randint(500, 4000), "dismounted_qty": r.randint(500, 4000),
         "diff_cnt": r.randint(0, 8), "diff_qty": r.randint(0, 60)}
        for s in (0, 10, 20, 30, 40)
    ]
    zones = [
        {"temperature_zone": z, "origin_count": r.randint(0, 20), "processing_count": r.randint(5, 30),
         "processed_count": r.randint(5, 30), "putting_count": r.randint(0, 15), "finish_count": r.randint(10, 60)}
        for z in (1, 2, 3)
    ]
    today = date.today()
    trend = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        trend.append({
            "stat_date": d.isoformat(),
            "process_task_count": r.randint(20, 90), "dismount_task_count": r.randint(5, 30),
            "process_task_qty": r.randint(2000, 15000), "dismount_task_qty": r.randint(500, 5000),
        })
    return {
        "plan_stats": [{"state": s, "cnt": r.randint(5, 50)} for s in (0, 10, 20, 30, 40)],
        "task_stats": task_stats,
        "split_task_stats": split,
        "temperature_zone_stats": zones,
        "biz_line_distribution": [{"biz_line": b, "name": n, "count": r.randint(20, 200)} for b, n in ((1, "生鲜"), (2, "冻品"), (3, "果蔬"))],
        "operator_stats": [{"user_name": u, "task_count": r.randint(5, 60), "qty": r.randint(500, 8000)} for u in USERS[:5]],
        "weekly_trend": trend,
        "focus": {"today_need": r.randint(20, 80), "today_finished": r.randint(10, 60), "overdue": r.randint(0, 12)},
    }


def monitor_alerts(warehouse_id: Optional[int]) -> list[dict[str, Any]]:
    r = _rng(f"alert-{warehouse_id}")
    now = datetime.now()
    alerts = []
    for i in range(120):
        cls = r.choice(CLASSES)
        alerts.append({
            "id": i + 1,
            "class_code": f"C{CLASSES.index(cls) + 1}",
            "class_name": cls,
            "module_code": f"M{i % 20 + 1}",
            "module_name": f"{cls}模块{i % 20 + 1}",
            "monitor_item_code": f"I{i + 1}",
            "monitor_item_name": f"监控项{i + 1}",
            "risk_level": r.choice(RISK_LEVELS),
            "state": r.choice((0, 1)),
            "msg": f"{cls}监控项{i + 1}触发告警",
            "trigger_time": (now - timedelta(minutes=r.randint(0, 1440))).isoformat(timespec="seconds"),
        })
    return alerts


def monitor_summary(warehouse_id: Optional[int]) -> dict[str, Any]:
    alerts = monitor_alerts(warehouse_id)
    return {
        "total_count": len(alerts),
        "high_count": sum(1 for a in alerts if a["risk_level"] == 10),
        "mid_count": sum(1 for a in alerts if a["risk_level"] == 20),
        "low_count": sum(1 for a in alerts if a["risk_level"] == 30),
    }


def monitor_module_stats(warehouse_id: Optional[int]) -> list[dict[str, Any]]:
    alerts = monitor_alerts(warehouse_id)
    acc: dict[tuple, int] = {}
    for a in alerts:
        key = (a["class_code"], a["class_name"], a["module_code"], a["module_name"], a["monitor_item_code"], a["monitor_item_name"], a["risk_level"])
        acc[key] = acc.get(key, 0) + 1
    return [
        {"class_code": k[0], "class_name": k[1], "module_code": k[2], "module_name": k[3],
         "monitor_item_code": k[4], "monitor_item_name": k[5], "risk_level": k[6], "count": v}
        for k, v in acc.items()
    ]


def monitor_trend_24h(warehouse_id: Optional[int]) -> list[dict[str, Any]]:
    r = _rng(f"trend-{warehouse_id}")
    now = datetime.now()
    return [
        {"hour": (now - timedelta(hours=h)).strftime("%m-%d %H:00"), "risk_level": lv, "count": r.randint(0, 9)}
        for h in range(23, -1, -1) for lv in RISK_LEVELS
    ]


def monitor_realtime_alerts(warehouse_id: Optional[int], limit: int = 20) -> list[dict[str, Any]]:
    alerts = sorted(monitor_alerts(warehouse_id), key=lambda a: a["trigger_time"], reverse=True)
    return alerts[:limit]


# ---------- 库位热力图 ----------
def location_regions(warehouse_id: Optional[int]) -> list[dict[str, Any]]:
    return [{"id": i, "name": f"{i}号库区", "warehouse_id": warehouse_id or 1} for i in range(1, 4)]


def location_areas(region_id: Optional[int]) -> list[dict[str, Any]]:
    return [{"id": (region_id or 1) * 10 + i, "name": f"{region_id or 1}区-{i}号库房", "region_id": region_id or 1} for i in range(1, 4)]


def location_cells(area_id: Optional[int]) -> list[dict[str, Any]]:
    base = (area_id or 11) * 1000
    cells = []
    for aisle in ("A", "B"):
        for line in range(1, 5):
            for floor in range(1, 4):
                cells.append({
                    "id": base + len(cells) + 1,
                    "code": f"{area_id or 11}-{aisle}-{line:02d}-{floor}",
                    "aisle": aisle, "line": f"{line:02d}", "floor": str(floor), "state": 1,
                })
    return cells


def location_heat(area_id: Optional[int]) -> list[dict[str, Any]]:
    r = _rng(f"heat-{area_id}")
    return [
        {"location_id": c["id"], "qty_total": round(r.uniform(0, 500), 1), "pick_frequency": r.randint(0, 300)}
        for c in location_cells(area_id)
    ]
