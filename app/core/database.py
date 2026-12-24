"""PostgreSQL 异步连接池单例管理器（Day 1：单例模式实现方式二 —— 生命周期托管单例）。

复习要点：
- 数据库引擎（AsyncEngine）内部维护着 TCP 连接池，非常昂贵，全应用必须且只能有一个实例。
- 在 FastAPI 中，不建议把引擎写成裸全局变量（否则进程退出时难清理、测试间也会互相污染），
  标准做法是交给 FastAPI 的 lifespan 生命周期钩子创建、挂载到 app.state.db，退出时 dispose()。
"""

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings


class DatabaseManager:
    """托管全局唯一的 SQLAlchemy 2.0 异步引擎与会话工厂。"""

    def __init__(self, settings: Settings) -> None:
        # 1. 创建全局唯一的异步引擎（底层使用 asyncpg 驱动与 PostgreSQL 通信）
        self._engine: AsyncEngine = create_async_engine(
            settings.database_url,
            pool_size=settings.db_pool_size,  # 连接池常驻 TCP 长连接数，避免每次查库重新握手
            echo=settings.db_echo,  # True 时在终端打印每条 SQL，排查问题用；线上建议 False
            pool_pre_ping=True,  # 每次借出连接前先发轻探针，云服务器空闲断连时自动重连
        )
        # 2. 创建异步会话工厂：每个 HTTP 请求都会从工厂领一个独立的 AsyncSession
        self._session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self._engine,  # 所有会话共享上面这一个连接池
            # 异步 SQLAlchemy 必配项：默认 commit 后 ORM 对象属性会标记过期，
            # 再次访问字段会尝试隐式发同步 SQL，在异步环境下会直接报 MissingGreenlet 错。
            expire_on_commit=False,
        )

    @property
    def engine(self) -> AsyncEngine:
        """返回底层异步引擎实例（@property 让调用方直接写 db.engine 而非 db.get_engine()）。"""
        return self._engine

    async def get_session(self) -> AsyncIterator[AsyncSession]:
        """为单次请求产出异步数据库会话。

        执行顺序：
        1. async with 打开一个新会话（从连接池借出连接）。
        2. yield 把 session 交给 FastAPI 路由函数使用。
        3. 路由函数执行完毕（即使中途抛异常），自动回到这里退出 async with 并归还连接。
        """
        async with self._session_factory() as session:
            yield session

    async def ping(self) -> bool:
        """执行最轻量的 SELECT 1 语句，探测云端 PostgreSQL 是否连通。"""
        async with self._engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True

    async def close(self) -> None:
        """服务关闭时优雅释放连接池中的所有连接，防止数据库连接泄漏。"""
        await self._engine.dispose()
