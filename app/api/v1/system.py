"""系统元信息与数据库连通性探测路由。

复习要点：
- 使用 APIRouter 按业务模块拆分接口，避免把所有路由堆在 app/main.py 里。
- 使用 Pydantic BaseModel 声明 response_model：FastAPI 会自动校验返回结构、
  过滤掉模型中未声明的多余字段（天然防敏感信息泄露），并自动生成 Swagger UI 文档。
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.api.deps import DbManagerDep, SettingsDep
from app.common.enums import AppEnv

# prefix 会自动拼在当前 router 下所有路由路径前面；tags 决定 Swagger UI (/docs) 中的分组名
router = APIRouter(prefix="/api/v1/system", tags=["system"])


class SystemInfoResponse(BaseModel):
    """脱敏后的系统配置摘要响应（刻意不声明 database_url，防止密码通过接口泄露）。"""

    app_name: str
    env: AppEnv
    db_configured: bool
    db_pool_size: int


class DbHealthResponse(BaseModel):
    """数据库探活响应模型。"""

    status: str
    database: str


# 完整访问路径：GET /api/v1/system/info
# 内部没有 await 异步 IO 操作，直接用普通 def（FastAPI 会自动放入线程池安全执行）
@router.get("/info", response_model=SystemInfoResponse)
def get_system_info(settings: SettingsDep) -> SystemInfoResponse:
    """返回全局配置单例摘要；settings 由 FastAPI 通过 Depends(get_settings) 自动注入。"""
    return SystemInfoResponse(
        app_name=settings.app_name,
        env=settings.app_env,
        db_configured=bool(settings.database_url),
        db_pool_size=settings.db_pool_size,
    )


# 完整访问路径：GET /api/v1/system/db-health
# 内部需要 await db.ping() 进行异步网络 IO，因此必须声明为 async def
@router.get("/db-health", response_model=DbHealthResponse)
async def check_db_health(db: DbManagerDep) -> DbHealthResponse:
    """向云端 PostgreSQL 执行 SELECT 1 探活；数据库不可达时返回 503 Service Unavailable。"""
    try:
        await db.ping()
    except Exception as exc:
        # 抛出 HTTPException 后，FastAPI 会自动拦截并转成标准 JSON 错误响应 {"detail": "..."}
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unavailable: {exc}",
        ) from exc
    return DbHealthResponse(status="ok", database="connected")
