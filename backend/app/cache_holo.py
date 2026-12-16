"""Hologres 查询结果进程内缓存。

适用场景：单容器 Docker 部署（uvicorn 单进程），亿级表聚合 4~12s，缓存后命中 <1ms。
TTL 由 HOLO_CACHE_TTL_SECONDS 控制（默认 3600s = 1 小时；设 86400 即 24 小时）。
注意：多进程/多副本部署时各进程各自缓存，数据最多延迟一个 TTL，对看板场景可接受。
"""
import functools
import logging
import os
import time
from typing import Any
from typing import Any, Callable

logger = logging.getLogger(__name__)

DEFAULT_TTL = int(os.getenv("HOLO_CACHE_TTL_SECONDS", "3600"))
_cache: dict[str, tuple[float, Any]] = {}


def cached_holo(ttl: int | None = None) -> Callable:
    """按函数名+参数缓存返回值；返回 None 不缓存（视为失败）。"""
    ttl = ttl if ttl is not None else DEFAULT_TTL

    def deco(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = f"{fn.__module__}.{fn.__qualname__}:{args}:{sorted(kwargs.items())}"
            hit = _cache.get(key)
            if hit and hit[0] > time.time():
                return hit[1]
            value = fn(*args, **kwargs)
            # Holo 已配置却回退到 mock（启动期瞬时失败）→ 不缓存，下次请求重试真实查询
            if value is not None and not _is_fallback(value):
                _cache[key] = (time.time() + ttl, value)
            return value
        return wrapper
    return deco


def _is_fallback(value: Any) -> bool:
    """service 层回退形态：(data, "mock") 或 {"source": "mock"}；Holo 未配置时允许缓存 mock。"""
    from app.config import HOLO_DATABASE_URL
    if not HOLO_DATABASE_URL:
        return False
    if isinstance(value, tuple) and len(value) == 2 and value[1] in ("mock", "local"):
        return True
    # dict 或 Pydantic 模型（营销接口返回 MarketingOverview/CrmOverview 对象）
    return getattr(value, "source", None) in ("mock", "local") or (isinstance(value, dict) and value.get("source") in ("mock", "local"))


def cache_stats() -> dict[str, Any]:
    """当前缓存配置与状态（health 接口输出，便于验证配置是否生效）。"""
    return {"ttl_seconds": DEFAULT_TTL, "entries": len(_cache)}


def clear_holo_cache() -> int:
    """清空缓存（运维/调试用）。返回清理条数。"""
    n = len(_cache)
    _cache.clear()
    logger.info("holo cache cleared: %s entries", n)
    return n
