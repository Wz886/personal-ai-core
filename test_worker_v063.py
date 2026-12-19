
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


TEST_DB = "./data/personal_ai_worker_test.db"

call_count = 0


async def fake_execute_task(title, description, attempt):
    global call_count

    call_count += 1

    print(f"[Fake AI] 第 {attempt} 次执行：{title}")

    # 第一次故意失败，第二次成功
    if attempt == 1:
        raise RuntimeError("模拟第一次执行失败")

    return "模拟执行成功：任务已完成"


async def main():

    global call_count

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

    # 将 Worker 临时切换到测试数据库
    worker.SessionLocal = TestSession

    # 替换 AI 执行函数，不调用 DeepSeek
    worker.execute_task = fake_execute_task

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    task_id = str(uuid.uuid4())

    # 创建一个允许重试 1 次的普通任务
    async with TestSession() as session:

        session.add(
            Task(
                id=task_id,
                title="Worker 重试测试",
                description="测试失败后自动重试",
                status="pending",
                task_type="normal",
                attempts=0,
                max_retries=1,
            )
        )

        await session.commit()

    print("\n========== 第一次执行 ==========")

    result1 = await worker.process_one_task()

    print("Worker 返回：", result1)

    async with TestSession() as session:

        task = await session.get(Task, task_id)

        print("任务状态：", task.status)
        print("执行次数：", task.attempts)

        assert task.status == "pending"
        assert task.attempts == 1

    print("第一次失败后重试状态正确")

    print("\n========== 第二次执行 ==========")

    result2 = await worker.process_one_task()

    print("Worker 返回：", result2)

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

        for execution in executions:
            print(
                f"执行记录 {execution.attempt}: "
                f"{execution.status}"
            )

        assert task.status == "succeeded"
        assert task.attempts == 2
        assert len(executions) == 2
        assert executions[0].status == "failed"
        assert executions[1].status == "succeeded"

    print("\n========== 全部测试通过 ==========")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
