from datetime import datetime

from sqlalchemy import String, Text, Integer, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, now


class TaskExecution(Base):
    __tablename__ = "task_executions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    task_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tasks.id"),
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=now
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    result: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    error: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    # 本次是第几次执行
    attempt: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1"
    )
