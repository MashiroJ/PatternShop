"""FastAPI 依赖注入装配中心（Dependency Injection）。

复习要点：
- FastAPI 的核心思想是「控制反转」：路由函数不需要自己创建配置或数据库连接，
  只需在函数参数中声明需要的依赖（例如 settings: SettingsDep），
  FastAPI 会在收到 HTTP 请求时自动调用对应的依赖函数并把结果注入进来。
- 好处：业务代码与具体实现解耦，单元测试时可用 app.dependency_overrides[原函数] = 替身函数
  一键替换真实数据库，无需连外网即可秒跑测试。
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import DatabaseManager


def get_db_manager(request: Request) -> DatabaseManager:
    """从 FastAPI 全局储物柜 app.state 中取出启动时创建的唯一 DatabaseManager。

    说明：FastAPI 会自动把当前请求的 Request 对象传进来，request.app 指向主应用实例。
    """
    return request.app.state.db


async def get_db_session(
    # 依赖嵌套：FastAPI 会先执行 get_db_manager 拿到 db，再把它作为参数传给 get_db_session
    db: Annotated[DatabaseManager, Depends(get_db_manager)],
) -> AsyncIterator[AsyncSession]:
    """为单次 HTTP 请求提供按请求隔离的 AsyncSession，请求结束时自动关闭释放。"""
    async for session in db.get_session():
        yield session


# PEP 593 Annotated 类型别名（FastAPI 官方推荐写法）：
# 把「静态类型提示」和「Depends 注入声明」打包在一起，路由签名会非常清爽。
SettingsDep = Annotated[Settings, Depends(get_settings)]
DbManagerDep = Annotated[DatabaseManager, Depends(get_db_manager)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db_session)]
