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
