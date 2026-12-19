
import re

from app.services.llm_service import generate_response
from app.schemas.plan import TaskPlan


class TaskPlanningError(Exception):
    """AI 任务规划异常"""
    pass


async def plan_task(
    title: str,
    description: str,
) -> TaskPlan:
    """
    调用大模型，将一个复杂任务拆解为结构化步骤。
    """

    system_prompt = """
你是一个专业的 AI 任务规划器。

你的工作是分析用户提交的任务，并将其拆解成可以逐步执行的子任务。

请严格遵守以下要求：

1. 首先理解用户的最终目标。
2. 将复杂任务拆解为清晰、具体、可执行的步骤。
3. 最多拆解为20个步骤。
4. 每个步骤都必须有明确的标题和详细描述。
5. 步骤应当按照合理的执行顺序排列。
6. 如果某一步依赖之前的步骤，必须在 dependencies 中填写对应步骤编号。
7. dependencies 使用从1开始的步骤编号。
8. 只能依赖当前步骤之前的步骤，不能依赖自身或后续步骤。
9. 如果某一步不依赖其他步骤，dependencies 返回空数组。
10. 不要为了凑数量而拆分任务，步骤数量应当合理。

必须只返回合法 JSON，不要返回 Markdown 代码块，也不要添加解释文字。

JSON 格式如下：

{
    "title": "任务标题",
    "goal": "任务最终目标",
    "steps": [
        {
            "title": "步骤标题",
            "description": "步骤具体内容",
            "dependencies": []
        }
    ]
}
"""

    user_prompt = f"""
请分析并拆解以下任务：

任务标题：
{title}

任务描述：
{description}

请生成完整的任务规划。
"""

    try:
        response = await generate_response(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.3,
            max_tokens=3000,
        )

        # 兼容模型偶尔返回 Markdown 代码块的情况
        response = response.strip()

        response = re.sub(
            r"^```(?:json)?\s*",
            "",
            response,
            flags=re.IGNORECASE,
        )

        response = re.sub(
            r"\s*```$",
            "",
            response,
        )

        # 提取 JSON 内容
        start = response.find("{")
        end = response.rfind("}")

        if start == -1 or end == -1 or end <= start:
            raise TaskPlanningError(
                "AI 没有返回有效的 JSON 结构"
            )

        json_text = response[start:end + 1]

        # 使用 Pydantic 校验规划结果
        plan = TaskPlan.model_validate_json(json_text)

        return plan

    except TaskPlanningError:
        raise

    except Exception as exc:
        raise TaskPlanningError(
            f"任务规划失败：{type(exc).__name__}: {exc}"
        ) from exc
