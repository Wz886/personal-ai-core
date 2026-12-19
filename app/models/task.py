
from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    Integer,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, now


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    title: Mapped[str] = mapped_column(
        String(200), nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text, default=""
    )

    status: Mapped[str] = mapped_column(
        String(30), default="pending"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=now
    )

    # 已经开始执行的次数
    attempts: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )

    # 最大重试次数，不包含第一次执行
    max_retries: Mapped[int] = mapped_column(
        Integer, default=3, server_default="3"
    )

    # 父任务 ID，主任务和普通任务为空
    parent_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("tasks.id"),
        nullable=True,
        index=True,
    )

    # normal：普通任务
    # main：主任务
    # sub：子任务
    task_type: Mapped[str] = mapped_column(
        String(20),
        default="normal",
        server_default="normal",
        nullable=False,
    )

    # 子任务执行顺序，从 1 开始
    sequence: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # 保存依赖步骤编号，例如 [1, 2]
    # 使用 JSON 字符串存储
    dependencies: Mapped[str] = mapped_column(
        Text,
        default="[]",
        server_default="[]",
        nullable=False,
    )
