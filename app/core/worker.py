
import asyncio
from uuid import uuid4

from sqlalchemy import select, update

from app.database import SessionLocal, now
from app.models.task import Task
from app.models.execution import TaskExecution
from app.services.task_executor import execute_task


# =====================================
# 一、启动恢复机制
# =====================================

async def recover_interrupted_tasks():

    print("[Recovery] 开始检查中断任务")

    async with SessionLocal() as session:

        result = await session.execute(
            select(Task).where(Task.status == "running")
        )

        tasks = result.scalars().all()

        for task in tasks:

            execution_result = await session.execute(
                select(TaskExecution)
                .where(
                    TaskExecution.task_id == task.id,
                    TaskExecution.status == "running",
                )
                .order_by(TaskExecution.started_at.desc())
                .limit(1)
            )

            execution = execution_result.scalar_one_or_none()

            if execution is not None:

                execution.status = "failed"
                execution.finished_at = now()
                execution.error = "服务异常中断，启动恢复机制已接管"

            # 主任务不允许由 Worker 执行
            if task.task_type == "main":

                task.status = "planned"

                print(
                    f"[Recovery] 主任务状态重置：{task.title}"
                )

                continue

            # 判断是否还有重试机会
            if task.attempts <= task.max_retries:

                if task.task_type == "sub":

                    # 子任务交给调度器重新检查依赖
                    task.status = "planned"

                    print(
                        f"[Recovery] 子任务等待重新调度：{task.title}"
                    )

                else:

                    # 普通任务可以直接重新排队
                    task.status = "pending"

                    print(
                        f"[Recovery] 普通任务重新排队：{task.title}"
                    )

            else:

                task.status = "failed"

                print(
                    f"[Recovery] 任务达到最大次数：{task.title}"
                )

        await session.commit()

    print("[Recovery] 中断任务检查完成")


# =====================================
# 二、任务领取和执行
# =====================================

async def process_one_task():

    async with SessionLocal() as session:

        # 只允许普通任务和已解锁的子任务进入执行队列
        result = await session.execute(
            select(Task)
            .where(
                Task.status == "pending",
                Task.task_type.in_(["normal", "sub"]),
            )
            .order_by(Task.created_at.asc())
            .limit(1)
        )

        task = result.scalar_one_or_none()

        if task is None:
            return False

        task_id = task.id

        # 条件更新，避免重复领取
        claim = await session.execute(
            update(Task)
            .where(
                Task.id == task_id,
                Task.status == "pending",
                Task.task_type.in_(["normal", "sub"]),
            )
            .values(
                status="running",
                attempts=Task.attempts + 1,
            )
        )

        if claim.rowcount != 1:

            await session.rollback()

            return False

        # 获取更新后的执行次数
        await session.refresh(task)

        title = task.title
        description = task.description
        attempt = task.attempts

        # 创建执行记录
        execution = TaskExecution(
            id=str(uuid4()),
            task_id=task_id,
            status="running",
            started_at=now(),
            attempt=attempt,
        )

        session.add(execution)

        await session.commit()

        execution_id = execution.id

    # =================================
    # 执行任务
    # =================================

    try:

        result_text = await execute_task(
            title,
            description,
            attempt,
        )

        async with SessionLocal() as session:

            execution = await session.get(
                TaskExecution,
                execution_id,
            )

            task = await session.get(
                Task,
                task_id,
            )

            execution.status = "succeeded"
            execution.finished_at = now()
            execution.result = result_text

            task.status = "succeeded"

            await session.commit()

        print(
            f"[Worker] 任务完成：{title}"
        )

    except Exception as exc:

        print(
            f"[Worker] 执行失败：{exc}"
        )

        async with SessionLocal() as session:

            execution = await session.get(
                TaskExecution,
                execution_id,
            )

            task = await session.get(
                Task,
                task_id,
            )

            execution.status = "failed"
            execution.finished_at = now()
            execution.error = str(exc)

            # 是否允许重试
            if task.attempts <= task.max_retries:

                task.status = "pending"

                print(
                    f"[Worker] 准备重试：{title}"
                )

            else:

                task.status = "failed"

                print(
                    f"[Worker] 已达到最大重试次数：{title}"
                )

            await session.commit()

    return True


# =====================================
# 三、Worker 循环
# =====================================

async def worker_loop():

    print("[Worker] Worker 已启动")

    while True:

        try:

            has_task = await process_one_task()

            if not has_task:

                await asyncio.sleep(2)

        except asyncio.CancelledError:

            raise

        except Exception as exc:

            print(
                f"[Worker] 循环错误：{exc}"
            )

            await asyncio.sleep(5)
