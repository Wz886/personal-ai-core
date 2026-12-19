
from pydantic import BaseModel, Field, model_validator


class PlanStep(BaseModel):
    """计划中的一个子任务"""

    title: str = Field(
        min_length=1,
        max_length=200,
    )

    description: str = Field(
        min_length=1,
        max_length=3000,
    )

    dependencies: list[int] = Field(
        default_factory=list,
    )


class TaskPlan(BaseModel):
    """AI 生成的完整任务计划"""

    title: str = Field(
        min_length=1,
        max_length=200,
    )

    goal: str = Field(
        min_length=1,
        max_length=3000,
    )

    steps: list[PlanStep] = Field(
        min_length=1,
        max_length=20,
    )

    @model_validator(mode="after")
    def validate_dependencies(self):

        for index, step in enumerate(self.steps):

            current_number = index + 1

            for dependency in step.dependencies:

                if dependency < 1:
                    raise ValueError(
                        "依赖步骤编号必须从 1 开始"
                    )

                if dependency >= current_number:
                    raise ValueError(
                        f"第 {current_number} 步不能依赖"
                        f"自身或后续步骤：{dependency}"
                    )

            if len(step.dependencies) != len(
                set(step.dependencies)
            ):
                raise ValueError(
                    f"第 {current_number} 步存在重复依赖"
                )

        return self
