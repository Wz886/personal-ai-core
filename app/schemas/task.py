
import json
from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)


# =====================================
# 一、普通任务创建
# =====================================

class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""


# =====================================
# 二、AI 规划任务创建
# =====================================

class TaskPlanCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=3000)


# =====================================
# 三、任务响应
# =====================================

class TaskResponse(BaseModel):
    id: str
    title: str
    description: str
    status: str
    created_at: datetime
    attempts: int
    max_retries: int

    parent_id: str | None = None
    task_type: str
    sequence: int | None = None
    dependencies: list[int] = Field(default_factory=list)

    @field_validator("dependencies", mode="before")
    @classmethod
    def parse_dependencies(cls, value):
        if isinstance(value, str):
            return json.loads(value)
        return value

    model_config = {"from_attributes": True}


# =====================================
# 四、任务树响应
# =====================================

class TaskTreeResponse(BaseModel):
    main_task: TaskResponse
    subtasks: list[TaskResponse]


# =====================================
# 五、执行记录响应
# =====================================

class ExecutionResponse(BaseModel):
    id: str
    task_id: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    result: str | None
    error: str | None
    attempt: int

    model_config = {"from_attributes": True}
