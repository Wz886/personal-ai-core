
import asyncio
import os
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
)

from app.database import Base
from app.models.task import Task
from app.models.execution import TaskExecution

import app.core.worker as worker


TEST_DB = "./data/personal_ai_failure_test.db"


async def always_fail(title, description, attempt):

    print(f"[Fake AI] 第 {attempt} 次执行：故意失败")

    raise RuntimeError(f"模拟第 {attempt} 次失败")


async def main():

    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{TEST_DB}",
        echo=False,
    )

    TestSession = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    worker.SessionLocal = TestSession
    worker.execute_task = always_fail

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    task_id = str(uuid.uuid4())

    async with TestSession() as session:

        session.add(
            Task(
                id=task_id,
                title="最终失败测试",
                description="测试重试次数耗尽",
                status="pending",
                task_type="normal",
                attempts=0,
                max_retries=2,
            )
        )

        await session.commit()

    print("\n========== 开始连续执行 ==========")

    for i in range(1, 4):

        print(f"\n--- 第 {i} 次调用 Worker ---")

        result = await worker.process_one_task()

        print("Worker 返回：", result)

    print("\n========== 检查最终结果 ==========")

    async with TestSession() as session:

        task = await session.get(Task, task_id)

        result = await session.execute(
            select(TaskExecution)
            .where(TaskExecution.task_id == task_id)
            .order_by(TaskExecution.attempt.asc())
        )

        executions = result.scalars().all()

        print("最终任务状态：", task.status)
        print("总执行次数：", task.attempts)
        print("执行记录数量：", len(executions))

        for execution in executions:

            print(
                f"第 {execution.attempt} 次："
                f"{execution.status}，错误：{execution.error}"
            )

        assert task.status == "failed"
        assert task.attempts == 3
        assert len(executions) == 3
        assert all(
            item.status == "failed"
            for item in executions
        )

    print("\n========== 最终失败测试通过 ==========")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
