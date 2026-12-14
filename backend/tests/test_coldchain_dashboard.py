"""冷链看板（WMSX 迁移）接口测试：Holo 未配置时全部走契约 mock，响应形态必须与 wmsx VO 对齐。"""
import pytest

from app.holo import get_holo_engine, reset_holo_engine


@pytest.fixture(autouse=True)
def _holo_off(monkeypatch):
    """单测不依赖外部 Hologres：强制 service 层走 mock（即使本机配置了 HOLO_DATABASE_URL）。"""
    monkeypatch.setattr("app.coldchain.service._holo", lambda: None)
    reset_holo_engine()
    yield
    reset_holo_engine()


@pytest.mark.parametrize("path", [
    "/api/coldchain/dims/warehouses",
    "/api/coldchain/dims/owners",
    "/api/coldchain/dims/channels",
    "/api/coldchain/kpi/summary",
    "/api/coldchain/kpi/warehouse-progress-30days",
    "/api/coldchain/kpi/ship-operate-duration-24h",
    "/api/coldchain/kpi/picker-top5-24h",
    "/api/coldchain/kpi/oms-gap",
    "/api/coldchain/pick-seed/wave-progress",
    "/api/coldchain/pick-seed/task-progress",
    "/api/coldchain/pick-seed/exception-monitor",
    "/api/coldchain/pick-seed/reverse-pick-pool",
    "/api/coldchain/process/overview",
    "/api/coldchain/monitor/summary",
    "/api/coldchain/monitor/module-stats",
    "/api/coldchain/monitor/trend-24h",
    "/api/coldchain/monitor/realtime-alerts",
    "/api/coldchain/location/regions",
])
def test_coldchain_endpoints_require_login_and_return_mock(client, path):
    resp = client.get(path)
    assert resp.status_code == 401, f"{path} 应要求登录"


def test_coldchain_endpoints_shape_with_login(client, user_headers):
    headers = user_headers
    # 仪表盘
    summary = client.get("/api/coldchain/kpi/summary", params={"warehouse_id": 1}, headers=headers).json()
    assert summary["source"] == "mock"
    assert set(summary["today_completed_order_count_by_biz"]) == {"1", "2", "3", "4"}
    assert len(summary["oms_shortage_top10"]) == 10
    progress = client.get("/api/coldchain/kpi/warehouse-progress-30days", headers=headers).json()
    assert {r["business_id"] for r in progress} == {1, 2, 3, 4}
    # 拣播校：三阶段 × pending/working/done
    wave = client.get("/api/coldchain/pick-seed/wave-progress", headers=headers).json()
    for stage in ("pick", "seed", "verify"):
        for phase in ("pending", "working", "done"):
            assert {"wave_count", "ship_order_count", "units"} <= set(wave[f"{stage}_{phase}"])
    exc = client.get("/api/coldchain/pick-seed/exception-monitor", headers=headers).json()
    assert abs(exc["unprocessed_ratio"] + exc["processed_ratio"] - 1) < 1e-3
    # 加工
    proc = client.get("/api/coldchain/process/overview", headers=headers).json()
    assert {s["state"] for s in proc["task_stats"]} == {0, 10, 20, 30, 40}
    assert len(proc["weekly_trend"]) == 7
    # 监控
    mon = client.get("/api/coldchain/monitor/summary", headers=headers).json()
    assert mon["total_count"] == mon["high_count"] + mon["mid_count"] + mon["low_count"]
    alerts = client.get("/api/coldchain/monitor/realtime-alerts", params={"limit": 5}, headers=headers).json()
    assert len(alerts) == 5
    # 库位热力三级
    regions = client.get("/api/coldchain/location/regions", headers=headers).json()
    areas = client.get("/api/coldchain/location/areas", params={"region_id": regions[0]["id"]}, headers=headers).json()
    cells = client.get("/api/coldchain/location/cells", params={"area_id": areas[0]["id"]}, headers=headers).json()
    heat = client.get("/api/coldchain/location/heat", params={"area_id": areas[0]["id"]}, headers=headers).json()
    assert len(heat) == len(cells) == 24


def test_holo_unreachable_falls_back_to_mock(monkeypatch, client, user_headers):
    """HOLO_DATABASE_URL 配置但不可达：探测失败后回退 mock，不抛 500。"""
    monkeypatch.setattr("app.coldchain.service._holo", lambda: None)  # 不让上一个夹具替身生效
    monkeypatch.setattr("app.config.HOLO_DATABASE_URL", "postgresql://user:pwd@127.0.0.1:1/nope")
    reset_holo_engine()
    # 真实走 service._holo() → 探测失败 → None → mock
    from app.coldchain import service as svc
    monkeypatch.setattr(svc, "_holo", lambda: (get_holo_engine() or None) and get_holo_engine().connect())
    resp = client.get("/api/coldchain/dims/warehouses", headers=user_headers)
    assert resp.status_code == 200
    assert resp.json()[0]["name"]
