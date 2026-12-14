"""
Hologres 只读引擎（BI 抽数契约数据源）。

与业务库 engine 并列：仅当 HOLO_DATABASE_URL 配置时才创建，始终只读；
未配置时 get_holo_engine() 返回 None，调用方回退 mock。
"""
import logging

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.config import HOLO_DATABASE_URL

logger = logging.getLogger(__name__)

_holo_engine = None
_holo_checked = False


def get_holo_engine():
    """返回 Hologres 只读 engine；未配置或不可达时返回 None（结果缓存，避免每次请求重连探测）。"""
    global _holo_engine, _holo_checked
    if _holo_checked:
        return _holo_engine
    _holo_checked = True
    if not HOLO_DATABASE_URL:
        return None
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
        logger.warning("Hologres 数据源不可用，冷链看板回退 mock: %s", exc)
        _holo_engine = None
    return _holo_engine


def reset_holo_engine() -> None:
    """测试用：清空缓存的 engine 探测结果。"""
    global _holo_engine, _holo_checked
    _holo_engine = None
    _holo_checked = False
