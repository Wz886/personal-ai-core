
import json
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.database import SessionLocal
from app.models.task import Task
from app.models.execution import TaskExecution
from app.schemas.task import (
    TaskCreate,
    TaskPlanCreate,
    TaskResponse,
    TaskTreeResponse,
    ExecutionResponse,
)
from app.services.task_planner import (
    plan_task,
    TaskPlanningError,
)


router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
)


# =====================================
# 一、创建普通任务
# =====================================

@router.post("", response_model=TaskResponse)
async def create_task(data: TaskCreate):

    async with SessionLocal() as session:

        task = Task(
            id=str(uuid4()),
            title=data.title,
            description=data.description,
            status="pending",
            attempts=0,
            max_retries=3,
            task_type="normal",
            parent_id=None,
            sequence=None,
            dependencies="[]",
        )

        session.add(task)

        await session.commit()
        await session.refresh(task)

        return task


# =====================================
# 二、AI 规划并创建主任务和子任务
# =====================================

@router.post(
    "/plan",
    response_model=TaskTreeResponse,
)
async def create_planned_task(data: TaskPlanCreate):

    # 1. 调用 AI Planner 生成计划
    try:

        plan = await plan_task(
            title=data.title,
            description=data.description,
        )

    except TaskPlanningError as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    # 2. 创建主任务
    main_task = Task(
        id=str(uuid4()),
        title=data.title,
        description=(
            f"{data.description}\n\n"
            f"AI 规划目标：{plan.goal}"
        ),
        status="planned",
        attempts=0,
        max_retries=3,
        task_type="main",
        parent_id=None,
        sequence=None,
        dependencies="[]",
    )

    # 3. 创建全部子任务
    subtasks = []

    for index, step in enumerate(plan.steps, start=1):

        subtask = Task(
            id=str(uuid4()),
            title=step.title,
            description=step.description,
            status="planned",
            attempts=0,
            max_retries=3,
            task_type="sub",
            parent_id=main_task.id,
            sequence=index,
            dependencies=json.dumps(
                step.dependencies,
                ensure_ascii=False,
            ),
        )

        subtasks.append(subtask)

    # 4. 在同一个事务中保存主任务和子任务
    try:

        async with SessionLocal() as session:

            async with session.begin():

                session.add(main_task)

                session.add_all(subtasks)

                await session.flush()

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"任务计划保存失败：{type(exc).__name__}",
        )

    # 5. 返回完整任务树
    return {
        "main_task": main_task,
        "subtasks": subtasks,
    }


# =====================================
# 三、获取任务列表
# =====================================

@router.get("", response_model=list[TaskResponse])
async def list_tasks():

    async with SessionLocal() as session:

        result = await session.execute(
            select(Task).order_by(Task.created_at.desc())
        )

        return result.scalars().all()


# =====================================
# 四、获取任务详情
# =====================================

@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):

    async with SessionLocal() as session:

        task = await session.get(Task, task_id)

        if task is None:
            raise HTTPException(
                status_code=404,
                detail="Task not found",
            )

        return task


# =====================================
# 五、获取主任务及其全部子任务
# =====================================

@router.get(
    "/{task_id}/tree",
    response_model=TaskTreeResponse,
)
async def get_task_tree(task_id: str):

    async with SessionLocal() as session:

        main_task = await session.get(Task, task_id)

        if main_task is None:
            raise HTTPException(
                status_code=404,
                detail="Task not found",
            )

        if main_task.task_type != "main":
            raise HTTPException(
                status_code=400,
                detail="该任务不是主任务",
            )

        result = await session.execute(
            select(Task)
            .where(Task.parent_id == task_id)
            .order_by(Task.sequence.asc())
        )

        subtasks = result.scalars().all()

        return {
            "main_task": main_task,
            "subtasks": subtasks,
        }


# =====================================
# 六、获取任务执行记录
# =====================================

@router.get(
    "/{task_id}/executions",
    response_model=list[ExecutionResponse],
)
async def list_task_executions(task_id: str):

    async with SessionLocal() as session:

        task = await session.get(Task, task_id)

        if task is None:
            raise HTTPException(
                status_code=404,
                detail="Task not found",
            )

        result = await session.execute(
            select(TaskExecution)
            .where(TaskExecution.task_id == task_id)
            .order_by(TaskExecution.started_at.desc())
        )

        return result.scalars().all()
