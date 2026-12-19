
import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.database import engine, Base
from app.models.task import Task
from app.models.execution import TaskExecution

from app.core.worker import (
    recover_interrupted_tasks,
    worker_loop,
)

from app.services.task_scheduler import scheduler_loop

from app.api.routes.tasks import router as tasks_router


# =====================================
# 一、数据库结构升级
# =====================================

async def upgrade_database():

    async with engine.begin() as conn:

        # 创建不存在的数据表
        await conn.run_sync(Base.metadata.create_all)

        # 检查 tasks 表字段
        result = await conn.exec_driver_sql(
            "PRAGMA table_info(tasks)"
        )

        task_columns = {
            row[1] for row in result.fetchall()
        }

        if "attempts" not in task_columns:
            await conn.exec_driver_sql(
                "ALTER TABLE tasks "
                "ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0"
            )

        if "max_retries" not in task_columns:
            await conn.exec_driver_sql(
                "ALTER TABLE tasks "
                "ADD COLUMN max_retries INTEGER NOT NULL DEFAULT 3"
            )

        # v0.6.2：主任务与子任务字段迁移

        if "parent_id" not in task_columns:
            await conn.exec_driver_sql(
                "ALTER TABLE tasks "
                "ADD COLUMN parent_id VARCHAR(36) "
                "REFERENCES tasks(id)"
            )

        if "task_type" not in task_columns:
            await conn.exec_driver_sql(
                "ALTER TABLE tasks "
                "ADD COLUMN task_type VARCHAR(20) "
                "NOT NULL DEFAULT 'normal'"
            )

        if "sequence" not in task_columns:
            await conn.exec_driver_sql(
                "ALTER TABLE tasks "
                "ADD COLUMN sequence INTEGER"
            )

        if "dependencies" not in task_columns:
            await conn.exec_driver_sql(
                "ALTER TABLE tasks "
                "ADD COLUMN dependencies TEXT "
                "NOT NULL DEFAULT '[]'"
            )

        # 为父任务 ID 创建索引
        await conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS "
            "ix_tasks_parent_id ON tasks(parent_id)"
        )

        # 检查 task_executions 表字段
        result = await conn.exec_driver_sql(
            "PRAGMA table_info(task_executions)"
        )

        execution_columns = {
            row[1] for row in result.fetchall()
        }

        if "attempt" not in execution_columns:
            await conn.exec_driver_sql(
                "ALTER TABLE task_executions "
                "ADD COLUMN attempt INTEGER NOT NULL DEFAULT 1"
            )

    print("[Database] 数据库结构检查完成")


# =====================================
# 二、应用生命周期
# =====================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    # 数据库初始化和升级
    await upgrade_database()

    # 先恢复异常中断的任务
    await recover_interrupted_tasks()

    # 先启动依赖调度器
    scheduler = asyncio.create_task(
        scheduler_loop()
    )

    # 再启动 Worker
    worker = asyncio.create_task(
        worker_loop()
    )

    print("[System] Personal AI Core v0.6.3 已启动")

    try:
        yield

    finally:

        # 先停止 Worker，避免继续领取新任务
        worker.cancel()

        with suppress(asyncio.CancelledError):
            await worker

        # 再停止调度器
        scheduler.cancel()

        with suppress(asyncio.CancelledError):
            await scheduler

        await engine.dispose()

        print("[System] Personal AI Core 已关闭")


# =====================================
# 三、创建 FastAPI 应用
# =====================================

app = FastAPI(
    title="Personal AI Core",
    description="个人 AI 系统核心服务",
    version="0.6.3",
    lifespan=lifespan,
)


# =====================================
# 四、注册路由
# =====================================

app.include_router(tasks_router)


# =====================================
# 五、基础接口
# =====================================

@app.get("/")
async def root():

    return {
        "name": "Personal AI Core",
        "version": "0.6.3",
        "status": "running",
    }


@app.get("/health")
async def health():

    return {"status": "healthy"}
