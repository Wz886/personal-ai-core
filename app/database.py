from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.orm import DeclarativeBase


# 数据库地址
DATABASE_URL = "sqlite+aiosqlite:///./data/personal_ai.db"


# 创建异步数据库引擎
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
)


# 数据库会话工厂
SessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# 统一获取 UTC 时间
def now():
    return datetime.now(timezone.utc)


# ORM 声明基类
class Base(DeclarativeBase):
    pass
