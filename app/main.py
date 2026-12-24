"""PatternShop FastAPI 应用入口。

复习要点：
- 应用工厂模式（create_app）：每次调用返回全新的 FastAPI 实例，避免测试间互相污染状态。
- lifespan 生命周期钩子：替代旧版 on_event("startup"/"shutdown")，统一管理全局单例资源
  （如 PostgreSQL 连接池）的初始化与优雅关闭。
- uvicorn 启动原理：`uvicorn app.main:app --reload` 中的 `:app` 加载的就是文件末尾的 app 变量。
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from app.api.v1.system import router as system_router
from app.core.config import get_settings
from app.core.database import DatabaseManager


class HealthResponse(BaseModel):
    """服务进程存活检查响应模型（不依赖数据库，用于最基础的存活探测）。"""

    status: str = "ok"
    service: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """FastAPI 应用生命周期管理器。

    执行时机：
    1. 服务启动、开始接收第一个 HTTP 请求之前：执行 yield 之前的代码（创建唯一连接池）。
    2. 服务运行期间：停在 yield 处，正常处理所有 HTTP 请求。
    3. 服务收到停止信号（如 Ctrl+C）退出时：执行 finally 块，优雅关闭连接池。
    """
    settings = get_settings()
    db_manager = DatabaseManager(settings)
    # 挂载到 app.state（FastAPI 官方预留的应用级状态容器），供 deps.py 中的依赖函数读取
    app.state.db = db_manager
    try:
        yield
    finally:
        await db_manager.close()


def create_app() -> FastAPI:
    """构建并配置 FastAPI 应用实例。"""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description="基于 Python 3.12 + FastAPI + PostgreSQL 的设计模式实战后端",
        version="0.1.0",
        lifespan=lifespan,  # 注册生命周期钩子
    )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health_check() -> HealthResponse:
        """基础健康检查接口。"""
        return HealthResponse(status="ok", service="pattern-shop")

    # 挂载各业务领域的子路由组（后续新增的支付/订单/商品路由都在这里注册）
    app.include_router(system_router)
    return app


# Uvicorn ASGI 服务器默认加载的应用实例入口
app = create_app()
