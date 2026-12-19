
import asyncio
import json

from sqlalchemy import select

from app.database import SessionLocal
from app.models.task import Task


TERMINAL_STATUSES = {
    "succeeded",
    "failed",
    "blocked",
}


async def schedule_tasks_once():

    changed = 0

    async with SessionLocal() as session:

        result = await session.execute(
            select(Task)
            .where(Task.task_type == "main")
            .order_by(Task.created_at.asc())
        )

        main_tasks = result.scalars().all()

        for main_task in main_tasks:

            # 终态主任务不再参与调度
            if main_task.status in TERMINAL_STATUSES:
                continue

            result = await session.execute(
                select(Task)
                .where(Task.parent_id == main_task.id)
                .order_by(Task.sequence.asc())
            )

            subtasks = result.scalars().all()

            if not subtasks:
                continue

            sequence_map = {
                task.sequence: task
                for task in subtasks
                if task.sequence is not None
            }

            # 一、检查子任务依赖

            for task in subtasks:

                if task.status not in {"planned", "pending"}:
                    continue

                # 解析依赖
                try:
                    dependencies = json.loads(
                        task.dependencies or "[]"
                    )
                except (json.JSONDecodeError, TypeError):

                    task.status = "blocked"
                    changed += 1
                    print(
                        f"[Scheduler] 依赖数据错误，阻断：{task.title}"
                    )
                    continue

                # 验证依赖格式
                if (
                    not isinstance(dependencies, list)
                    or any(
                        type(dep) is not int or dep < 1
                        for dep in dependencies
                    )
                    or len(dependencies) != len(set(dependencies))
                ):

                    task.status = "blocked"
                    changed += 1
                    print(
                        f"[Scheduler] 依赖格式无效，阻断：{task.title}"
                    )
                    continue

                # 依赖必须指向前序步骤
                if any(
                    task.sequence is None or dep >= task.sequence
                    for dep in dependencies
                ):

                    task.status = "blocked"
                    changed += 1
                    print(
                        f"[Scheduler] 依赖顺序错误，阻断：{task.title}"
                    )
                    continue

                dependency_tasks = [
                    sequence_map.get(dep)
                    for dep in dependencies
                ]

                # 依赖步骤不存在
                if any(item is None for item in dependency_tasks):

                    task.status = "blocked"
                    changed += 1
                    print(
                        f"[Scheduler] 找不到依赖任务，阻断：{task.title}"
                    )
                    continue

                dependency_statuses = [
                    item.status
                    for item in dependency_tasks
                ]

                # 有前置任务最终失败
                if any(
                    status in {"failed", "blocked"}
                    for status in dependency_statuses
                ):

                    task.status = "blocked"
                    changed += 1
                    print(
                        f"[Scheduler] 前置任务失败，阻断：{task.title}"
                    )

                # 所有前置任务成功
                elif all(
                    status == "succeeded"
                    for status in dependency_statuses
                ):

                    if task.status != "pending":

                        task.status = "pending"
                        changed += 1
                        print(
                            f"[Scheduler] 解锁任务：{task.title}"
                        )

                # 依赖尚未全部完成
                else:

                    if task.status == "pending":

                        task.status = "planned"
                        changed += 1

            # 二、汇总主任务状态

            statuses = [
                task.status
                for task in subtasks
            ]

            if all(
                status == "succeeded"
                for status in statuses
            ):

                main_status = "succeeded"

            elif all(
                status in TERMINAL_STATUSES
                for status in statuses
            ):

                main_status = "failed"

            elif any(
                status != "planned"
                for status in statuses
            ):

                main_status = "running"

            else:

                main_status = "planned"

            if main_task.status != main_status:

                main_task.status = main_status
                changed += 1

                print(
                    f"[Scheduler] 主任务状态更新："
                    f"{main_task.title} -> {main_status}"
                )

        await session.commit()

    return changed


async def scheduler_loop():

    print("[Scheduler] 依赖调度器已启动")

    while True:

        try:

            await schedule_tasks_once()
            await asyncio.sleep(2)

        except asyncio.CancelledError:
            raise

        except Exception as exc:

            print(
                f"[Scheduler] 调度循环错误：{exc}"
            )

            await asyncio.sleep(5)
