"""全局配置单例模块（Day 1：单例模式实现方式一 —— 函数缓存单例）。

复习要点：
- 为什么不用手写 __new__ 写单例？在 Python + FastAPI 中，pydantic-settings 配合
  @lru_cache(maxsize=1) 既能保证全应用只解析一次 .env 文件，又方便在单元测试中通过
  get_settings.cache_clear() 一键重置配置，避免全局状态污染。
- 配置读取优先级：操作系统环境变量 > 项目根目录 .env 文件 > 类字段默认值。
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.common.enums import AppEnv


class Settings(BaseSettings):
    """应用全局配置模型（继承 BaseSettings 后会自动按字段名匹配环境变量，大小写不敏感）。"""

    model_config = SettingsConfigDict(
        env_file=".env",  # 自动读取项目根目录的 .env 文件；不写则只读取终端环境变量
        env_file_encoding="utf-8",  # 显式指定 UTF-8 编码，防止含中文的配置值乱码
        extra="ignore",  # .env 中出现未在此类声明的多余键时直接忽略，不抛校验异常
    )

    # 以下字段名会自动匹配 .env 中的大写同名键（如 app_name <-> APP_NAME）
    app_name: str = "PatternShop API"
    app_env: AppEnv = AppEnv.DEV
    # SQLAlchemy 异步连接串格式：postgresql+asyncpg://<用户>:<密码>@<主机>:<端口>/<库名>
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/patternshop"
    db_pool_size: int = 5
    db_echo: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """获取全局唯一的配置实例。

    工作机制：
    - 首次调用时执行 Settings()，读取并校验 .env 后把对象缓存在内存中。
    - 后续任何地方再调用 get_settings()，都会直接返回内存中同一个对象（s1 is s2 为 True）。
    """
    return Settings()
