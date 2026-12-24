"""Day 1 单例模式（全局配置 + PostgreSQL 连接池生命周期）单元测试。"""

from fastapi.testclient import TestClient

from app.api.deps import get_db_manager
from app.core.config import get_settings
from app.main import create_app


class _HealthyDbStub:
    """模拟健康数据库的测试替身（避免单测依赖真实外网 PostgreSQL）。"""

    async def ping(self) -> bool:
        return True


class _BrokenDbStub:
    """模拟数据库不可达异常的测试替身。"""

    async def ping(self) -> bool:
        raise RuntimeError("connection refused")


def test_settings_singleton_returns_same_instance() -> None:
    """验证 lru_cache 保证多次调用 get_settings() 返回内存中同一个对象。"""
    get_settings.cache_clear()
    first = get_settings()
    second = get_settings()

    # `is` 比较内存地址，确认是同一个实例而非仅仅值相等
    assert first is second


def test_settings_cache_clear_creates_new_instance() -> None:
    """验证测试场景下可通过 cache_clear() 重置配置单例。"""
    get_settings.cache_clear()
    first = get_settings()
    get_settings.cache_clear()
    second = get_settings()

    assert first is not second


def test_lifespan_initializes_single_db_manager() -> None:
    """验证 with TestClient(app) 触发 lifespan，且全程共享同一个 DatabaseManager。"""
    app = create_app()
    # 必须使用 with 上下文管理器，TestClient 才会执行 lifespan 的启动和关闭逻辑
    with TestClient(app) as client:
        db_first = app.state.db
        response = client.get("/api/v1/system/info")
        db_second = app.state.db

    assert response.status_code == 200
    assert db_first is db_second
    body = response.json()
    assert body["app_name"] == "PatternShop API"
    assert body["db_configured"] is True
    assert "database_url" not in body


def test_db_health_returns_200_when_healthy() -> None:
    """验证通过 dependency_overrides 注入健康替身时，/db-health 返回 200。"""
    app = create_app()
    # FastAPI 核心测试技巧：将路由依赖 get_db_manager 临时替换为内存替身
    app.dependency_overrides[get_db_manager] = lambda: _HealthyDbStub()

    with TestClient(app) as client:
        response = client.get("/api/v1/system/db-health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_db_health_returns_503_when_database_unavailable() -> None:
    """验证数据库探活失败时，/db-health 返回 503 并附带错误详情。"""
    app = create_app()
    app.dependency_overrides[get_db_manager] = lambda: _BrokenDbStub()

    with TestClient(app) as client:
        response = client.get("/api/v1/system/db-health")

    assert response.status_code == 503
    assert "connection refused" in response.json()["detail"]
