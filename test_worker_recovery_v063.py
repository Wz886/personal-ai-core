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


TEST_DB = "./data/personal_ai_recovery_test.db"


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

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    task_ids = {
        "normal_retry": str(uuid.uuid4()),
        "normal_failed": str(uuid.uuid4()),
        "sub_retry": str(uuid.uuid4()),
    }

    async with TestSession() as session:

        tasks = [
            Task(
                id=task_ids["normal_retry"],
                title="普通任务恢复测试",
                status="running",
                task_type="normal",
                attempts=1,
                max_retries=3,
            ),
            Task(
                id=task_ids["normal_failed"],
                title="普通任务耗尽重试恢复测试",
                status="running",
                task_type="normal",
                attempts=3,
                max_retries=2,
            ),
            Task(
                id=task_ids["sub_retry"],
                title="子任务恢复测试",
                status="running",
                task_type="sub",
                attempts=1,
                max_retries=3,
                parent_id=str(uuid.uuid4()),
                sequence=1,
                dependencies="[]",
            ),
        ]

        session.add_all(tasks)

        for task in tasks:
            session.add(
                TaskExecution(
                    id=str(uuid.uuid4()),
                    task_id=task.id,
                    status="running",
                    attempt=task.attempts,
                )
            )

        await session.commit()

    print("\n========== 开始恢复测试 ==========")

    await worker.recover_interrupted_tasks()

    print("\n========== 检查恢复结果 ==========")

    async with TestSession() as session:

        for name, task_id in task_ids.items():

            task = await session.get(Task, task_id)

            print(
                f"{task.title}："
                f"状态={task.status}，"
                f"执行次数={task.attempts}"
            )

            assert task is not None

        assert (
            await session.get(
                Task,
                task_ids["normal_retry"]
            )
        ).status == "pending"

        assert (
            await session.get(
                Task,
                task_ids["normal_failed"]
            )
        ).status == "failed"

        assert (
            await session.get(
                Task,
                task_ids["sub_retry"]
            )
        ).status == "planned"

        result = await session.execute(
            select(TaskExecution)
        )

        executions = result.scalars().all()

        assert len(executions) == 3

        for execution in executions:
            assert execution.status == "failed"
            assert execution.finished_at is not None
            assert execution.error is not None

        print("\n所有执行记录均已正确关闭")

    print("\n========== 恢复测试全部通过 ==========")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
