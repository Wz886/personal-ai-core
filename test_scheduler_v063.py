
import asyncio
import json
import os
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.database import Base
from app.models.task import Task
import app.services.task_scheduler as scheduler


TEST_DB = "./data/personal_ai_test.db"


def new_id():
    return str(uuid.uuid4())


async def main():

    # 删除旧测试数据库，不影响正式数据库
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

    # 将真实调度器临时指向测试数据库
    scheduler.SessionLocal = TestSession

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    main_id = new_id()

    tasks = [
        Task(
            id=main_id,
            title="测试主任务",
            status="planned",
            task_type="main",
        ),
        Task(
            id=new_id(),
            title="步骤1",
            status="succeeded",
            task_type="sub",
            parent_id=main_id,
            sequence=1,
            dependencies="[]",
        ),
        Task(
            id=new_id(),
            title="步骤2",
            status="planned",
            task_type="sub",
            parent_id=main_id,
            sequence=2,
            dependencies="[1]",
        ),
        Task(
            id=new_id(),
            title="步骤3",
            status="planned",
            task_type="sub",
            parent_id=main_id,
            sequence=3,
            dependencies="[2]",
        ),
        Task(
            id=new_id(),
            title="步骤4（独立分支）",
            status="planned",
            task_type="sub",
            parent_id=main_id,
            sequence=4,
            dependencies="[]",
        ),
    ]

    async with TestSession() as session:
        session.add_all(tasks)
        await session.commit()

    print("\n========== 测试一：初始解锁 ==========")

    await scheduler.schedule_tasks_once()

    async with TestSession() as session:
        result = await session.execute(
            select(Task)
            .where(Task.parent_id == main_id)
            .order_by(Task.sequence)
        )
        subtasks = result.scalars().all()

        for task in subtasks:
            print(task.title, "->", task.status)

        assert subtasks[1].status == "pending"
        assert subtasks[2].status == "planned"
        assert subtasks[3].status == "pending"

    print("测试一通过：依赖解锁正确")

    print("\n========== 测试二：模拟步骤2最终失败 ==========")

    async with TestSession() as session:
        result = await session.execute(
            select(Task).where(
                Task.parent_id == main_id,
                Task.sequence == 2,
            )
        )
        task = result.scalar_one()
        task.status = "failed"
        await session.commit()

    await scheduler.schedule_tasks_once()

    async with TestSession() as session:
        result = await session.execute(
            select(Task)
            .where(Task.parent_id == main_id)
            .order_by(Task.sequence)
        )
        subtasks = result.scalars().all()

        for task in subtasks:
            print(task.title, "->", task.status)

        assert subtasks[1].status == "failed"
        assert subtasks[2].status == "blocked"
        assert subtasks[3].status == "pending"

    print("测试二通过：失败传播正确，独立分支未被阻断")

    print("\n========== 测试三：独立分支完成 ==========")

    async with TestSession() as session:
        result = await session.execute(
            select(Task).where(
                Task.parent_id == main_id,
                Task.sequence == 4,
            )
        )
        task = result.scalar_one()
        task.status = "succeeded"
        await session.commit()

    await scheduler.schedule_tasks_once()

    async with TestSession() as session:
        result = await session.execute(
            select(Task).where(Task.id == main_id)
        )
        main_task = result.scalar_one()

        print("主任务状态：", main_task.status)

        assert main_task.status == "failed"

    print("测试三通过：主任务最终失败状态正确")

    await engine.dispose()

    print("\n========== 全部测试通过 ==========")


if __name__ == "__main__":
    asyncio.run(main())
