"""PatternShop FastAPI 应用入口。

设计要点：
- 使用 create_app() 工厂函数创建 FastAPI 实例，方便测试隔离与后续按模式挂载子路由。
- 提供 /health 健康检查端点，验证服务启动与 Pydantic 响应序列化链路。
"""

from fastapi import FastAPI
from pydantic import BaseModel


class HealthResponse(BaseModel):
    """健康检查响应模型"""

    status: str = "ok"
    service: str


def create_app() -> FastAPI:
    """构建并配置 FastAPI 应用实例。"""
    app = FastAPI(
        title="PatternShop API",
        description="基于 Python 3.12 + FastAPI 的高频设计模式实战工程",
        version="0.1.0",
    )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health_check() -> HealthResponse:
        return HealthResponse(status="ok", service="pattern-shop")

    return app


app = create_app()
