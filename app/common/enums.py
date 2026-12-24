"""跨模块共享的通用枚举定义。"""

from enum import StrEnum


class AppEnv(StrEnum):
    """应用运行环境枚举（继承 StrEnum 后成员本身就是 str，JSON 序列化直接输出字符串值）。"""

    DEV = "dev"
    TEST = "test"
    PROD = "prod"
