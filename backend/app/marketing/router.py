"""数字营销（Hologres 数据源）。

数据源：
- public.ads_sales_analyze_products_detail  销售明细（117 列：日期/渠道/客户/金额/品类/地区/优惠券）
- public.dwd_benlai_newpromotions_sohits_f  促销命中明细
CRM 营销表（dwd_crm_marketing_*、会员、礼品卡）为外部表，当前只读账号无扫描权限 →
会员明细/营销活动 CRUD 仍走本地演示接口（/api/digital-marketing/*）。
"""
import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.holo import get_holo_engine
from app.cache_holo import cached_holo

SALES = 'public."ads_sales_analyze_products_detail"'
PROMO = 'public."dwd_benlai_newpromotions_sohits_f"'
NEW_CUST = "isnew_customer = '是'"


class _JSON(JSONResponse):
    """Hologres numeric/date → 可 JSON 序列化类型。"""

    def render(self, content) -> bytes:
        def default(o):
            if isinstance(o, Decimal):
                return float(o)
            if isinstance(o, date):
                return o.isoformat()
            return str(o)
        return json.dumps(content, ensure_ascii=False, default=default, separators=(",", ":")).encode()


router = APIRouter(default_response_class=_JSON)


class TrendPoint(BaseModel):
    date: date
    sales: float = 0
    orders: int = 0
    new_customers: int = 0
    coupon_amt: float = 0


class ChannelStat(BaseModel):
    name: str
    sales: float = 0
    orders: int = 0
    customers: int = 0
    new_customers: int = 0


class NameValue(BaseModel):
    name: str
    value: float = 0


class MarketingOverview(BaseModel):
    source: Literal["holo", "local"]
    today: dict[str, Any] = Field(default_factory=dict)
    yesterday: dict[str, Any] = Field(default_factory=dict)
    trend: list[TrendPoint] = Field(default_factory=list)
    channels: list[ChannelStat] = Field(default_factory=list)
    categories: list[NameValue] = Field(default_factory=list)
    regions: list[NameValue] = Field(default_factory=list)
    promotions: list[NameValue] = Field(default_factory=list)
    coupon: dict[str, Any] = Field(default_factory=dict)


def _conn() -> Optional[Connection]:
    eng = get_holo_engine()
    return eng.connect() if eng else None


def _rows(conn: Connection, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(text(sql), params).mappings()]


def _num(v: Any) -> float:
    return float(v) if v is not None else 0.0


def _day_summary(conn: Connection, d: date) -> dict[str, Any]:
    r = _rows(conn, f"""
        SELECT COALESCE(SUM(net_amt), 0) AS sales, COUNT(DISTINCT sosysno) AS orders,
               COUNT(DISTINCT CASE WHEN {NEW_CUST} THEN customersysno END) AS new_customers,
               COALESCE(SUM(coupon_amt), 0) AS coupon_amt, COUNT(DISTINCT customersysno) AS customers
        FROM {SALES} WHERE odate >= :d AND odate < :d2
    """, {"d": d, "d2": d + timedelta(days=1)})[0]
    return {"sales": _num(r["sales"]), "orders": int(r["orders"]), "new_customers": int(r["new_customers"]),
            "coupon_amt": _num(r["coupon_amt"]), "customers": int(r["customers"])}


@router.get("/overview", response_model=MarketingOverview, operation_id="marketing_holo_overview")
def overview(days: int = Query(default=30, ge=7, le=90)) -> MarketingOverview:
    return _overview_cached(days)


@cached_holo()  # 概览含"今日"指标，沿用默认 TTL(HOLO_CACHE_TTL_SECONDS, 默认 1h)
def _overview_cached(days: int) -> MarketingOverview:
    """数字营销概览：今日/昨日、近 N 天趋势、渠道、品类、地区、促销命中、优惠券（数据源 Hologres）"""
    conn = _conn()
    if conn is None:
        return MarketingOverview(source="local")
    try:
        today = date.today()
        trend = [TrendPoint(date=r["d"], sales=_num(r["sales"]), orders=int(r["orders"]),
                            new_customers=int(r["nc"]), coupon_amt=_num(r["ca"]))
                 for r in _rows(conn, f"""
            SELECT odate::date AS d, SUM(net_amt) AS sales, COUNT(DISTINCT sosysno) AS orders,
                   COUNT(DISTINCT CASE WHEN {NEW_CUST} THEN customersysno END) AS nc, SUM(coupon_amt) AS ca
            FROM {SALES} WHERE odate >= CURRENT_DATE - :days GROUP BY 1 ORDER BY 1
        """, {"days": days})]
        channels = [ChannelStat(name=r["ch"] or "未知", sales=_num(r["sales"]), orders=int(r["orders"]),
                                customers=int(r["cust"]), new_customers=int(r["nc"]))
                    for r in _rows(conn, f"""
            SELECT TRIM(channelname) AS ch, SUM(net_amt) AS sales, COUNT(DISTINCT sosysno) AS orders,
                   COUNT(DISTINCT customersysno) AS cust,
                   COUNT(DISTINCT CASE WHEN {NEW_CUST} THEN customersysno END) AS nc
            FROM {SALES} WHERE odate >= CURRENT_DATE - :days GROUP BY 1 ORDER BY 2 DESC LIMIT 8
        """, {"days": days})]
        categories = [NameValue(name=r["n"] or "其他", value=_num(r["v"])) for r in _rows(conn, f"""
            SELECT category1_name AS n, SUM(net_amt) AS v FROM {SALES}
            WHERE odate >= CURRENT_DATE - :days GROUP BY 1 ORDER BY 2 DESC LIMIT 10
        """, {"days": days})]
        regions = [NameValue(name=r["n"] or "未知", value=_num(r["v"])) for r in _rows(conn, f"""
            SELECT provincename AS n, SUM(net_amt) AS v FROM {SALES}
            WHERE odate >= CURRENT_DATE - :days GROUP BY 1 ORDER BY 2 DESC LIMIT 8
        """, {"days": days})]
        promotions = [NameValue(name=f"促销类型{r['t']}", value=_num(r["v"])) for r in _rows(conn, f"""
            SELECT promotions_type AS t, COUNT(DISTINCT so_sys_no) AS v FROM {PROMO}
            WHERE create_time >= CURRENT_DATE - :days AND promotions_type IS NOT NULL GROUP BY 1 ORDER BY 2 DESC
        """, {"days": days})]
        c = _rows(conn, f"""
            SELECT COUNT(DISTINCT couponbatchno) FILTER (WHERE couponbatchno IS NOT NULL) AS batches,
                   COUNT(DISTINCT sosysno) FILTER (WHERE coupon_amt > 0) AS orders, SUM(coupon_amt) AS amount
            FROM {SALES} WHERE odate >= CURRENT_DATE - :days
        """, {"days": days})[0]
        return MarketingOverview(
            source="holo",
            today=_day_summary(conn, today),
            yesterday=_day_summary(conn, today - timedelta(days=1)),
            trend=trend, channels=channels, categories=categories, regions=regions, promotions=promotions,
            coupon={"batches": int(c["batches"]), "orders": int(c["orders"]), "amount": _num(c["amount"])},
        )
    finally:
        conn.close()


# ====================== CRM：会员 / 触达 / 营销活动（MaxCompute 外部表） ======================
# 分区表 ds 为文本 'YYYY-MM-DD'，必须用字面量过滤以触发分区裁剪（单次扫描 ≤512 个分区）
def _ds(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def _safe(conn: Connection, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    """单表查询失败（无权限/分区超限）不拖垮整个接口，返回空并记日志。"""
    import logging
    try:
        return _rows(conn, sql, params)
    except Exception as exc:  # noqa: BLE001
        logging.getLogger(__name__).warning("marketing crm query failed: %s | %s", sql[:80].replace("\n", " "), str(exc)[:160])
        return []


class CrmOverview(BaseModel):
    source: Literal["holo", "local"]
    members: dict[str, Any] = Field(default_factory=dict)
    member_new_trend: list[TrendPoint] = Field(default_factory=list)
    member_rank: list[NameValue] = Field(default_factory=list)
    reach: list[ChannelStat] = Field(default_factory=list)
    reach_trend: dict[str, list[TrendPoint]] = Field(default_factory=dict)
    campaigns: list[dict[str, Any]] = Field(default_factory=list)
    campaign_types: list[NameValue] = Field(default_factory=list)


@router.get("/crm", response_model=CrmOverview, operation_id="marketing_holo_crm")
def crm_overview(days: int = Query(default=30, ge=7, le=90)) -> CrmOverview:
    return _crm_cached(days)


@cached_holo(ttl=86400)  # CRM 外部表为按天分区(ds)的 T+1 数据，缓存 24h
def _crm_cached(days: int) -> CrmOverview:
    """会员分析 + 触达分析（电话/企微/短信/推送/优惠券）+ 营销活动列表（数据源 MaxCompute 外部表）"""
    conn = _conn()
    if conn is None:
        return CrmOverview(source="local")
    ds = _ds(days)
    try:
        m = _rows(conn, f"""
            SELECT COUNT(*) AS total,
                   COUNT(*) FILTER (WHERE status = 0) AS active,
                   COUNT(*) FILTER (WHERE register_time >= :ds) AS new_cnt,
                   COUNT(*) FILTER (WHERE last_login_time >= :ds) AS active_30d,
                   COUNT(*) FILTER (WHERE gender = 2) AS female, COUNT(*) FILTER (WHERE gender = 1) AS male
            FROM public."dim_customer_f"
        """, {"ds": ds})
        mc = m[0] if m else {}
        members = {"total": int(mc.get("total") or 0), "active": int(mc.get("active") or 0), "new_30d": int(mc.get("new_cnt") or 0),
                   "active_30d": int(mc.get("active_30d") or 0), "female": int(mc.get("female") or 0), "male": int(mc.get("male") or 0)}
        new_trend = [TrendPoint(date=r["d"], new_customers=int(r["n"])) for r in _safe(conn, f"""
            SELECT register_time::date AS d, COUNT(*) AS n FROM public."dim_customer_f"
            WHERE register_time >= :ds GROUP BY 1 ORDER BY 1
        """, {"ds": ds})]
        rank = [NameValue(name=f"等级{r['r']}", value=int(r["n"])) for r in _safe(conn, """
            SELECT customer_rank AS r, COUNT(*) AS n FROM public."dim_customer_f" GROUP BY 1 ORDER BY 2 DESC LIMIT 6
        """, {})]

        channels = [
            ("电话外呼", "dwd_crm_marketing_call_his_i", "createtime", None),
            ("电话回访", "dwd_crm_marketing_call_return_his_d", "createtime", None),
            ("企微触达", "dwd_crm_marketing_mtxweixin_his_i", "createtime", None),
            ("短信发送", "dwd_crm_marketing_sms_his_backup_i", "createdate", "arrivalstatus"),
            ("App推送", "crm_crm_send_push_his", "createdate", None),
            ("优惠券发放", "dwd_crm_marketing_coupon_his", "createdate", "couponquantity"),
        ]
        reach, trend = [], {}
        for name, tbl, tcol, extra in channels:
            cnt = _safe(conn, f'SELECT COUNT(*) AS c FROM public."{tbl}" WHERE ds >= :ds', {"ds": ds})
            row = {"name": name, "orders": int(cnt[0]["c"]) if cnt else 0}
            if extra == "couponquantity":
                q = _safe(conn, f'SELECT COALESCE(SUM({extra}), 0) AS s FROM public."{tbl}" WHERE ds >= :ds', {"ds": ds})
                row["sales"] = _num(q[0]["s"]) if q else 0.0
            if extra == "arrivalstatus":
                q = _safe(conn, f"""SELECT COUNT(*) FILTER (WHERE {extra} = 1) AS ok, COUNT(*) AS c FROM public."{tbl}" WHERE ds >= :ds""", {"ds": ds})
                row["customers"] = int(q[0]["ok"]) if q else 0  # 达成数
            reach.append(ChannelStat(**row))
            trend[name] = [TrendPoint(date=r["d"], orders=int(r["n"])) for r in _safe(conn, f"""
                SELECT {tcol}::date AS d, COUNT(*) AS n FROM public."{tbl}" WHERE ds >= :ds GROUP BY 1 ORDER BY 1
            """, {"ds": ds})]

        camps = _safe(conn, f"""
            SELECT sysno, title, marketingtype, marketingstatus, datastatus, customercount, pushcount, weixincount,
                   phonecount, totalso, createusername, createdate
            FROM public."dwd_crm_marketing_master_i" WHERE isdelete = 0 AND createdate >= :ds
            ORDER BY createdate DESC LIMIT 50  -- 该表 ds 恒为 1990-01-01（非分区），按 createdate 过滤
        """, {"ds": ds})
        for c in camps:
            c["createdate"] = c["createdate"].strftime("%Y-%m-%d %H:%M") if c["createdate"] else None
            c["totalso"] = _num(c["totalso"])
        ctypes = [NameValue(name=r["t"] or "未知", value=int(r["n"])) for r in _safe(conn, """
            SELECT marketingtype AS t, COUNT(*) AS n FROM public."dwd_crm_marketing_master_i"
            WHERE isdelete = 0 AND createdate >= :ds GROUP BY 1 ORDER BY 2 DESC LIMIT 8
        """, {"ds": ds})]
        return CrmOverview(source="holo", members=members, member_new_trend=new_trend, member_rank=rank,
                           reach=reach, reach_trend=trend, campaigns=camps, campaign_types=ctypes)
    finally:
        conn.close()
