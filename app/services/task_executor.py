
import asyncio

from app.services.llm_service import generate_response


async def execute_task(
    title: str,
    description: str,
    attempt: int,
) -> str:

    print(
        f"[Worker] 开始执行：{title} "
        f"(第 {attempt} 次)"
    )

    # ==========================================
    # 第一部分：保留原有测试逻辑
    # ==========================================

    is_test_task = any(
        marker in description
        for marker in [
            "[TEST_LONG]",
            "[TEST_FAIL_TWICE]",
            "[TEST_ALWAYS_FAIL]",
        ]
    )

    if is_test_task:

        # 长任务测试：模拟执行30秒
        if "[TEST_LONG]" in description:
            print("[Worker] 进入长任务测试，预计执行30秒")
            await asyncio.sleep(30)
        else:
            await asyncio.sleep(3)

        # 前两次失败，第三次成功
        if "[TEST_FAIL_TWICE]" in description:
            if attempt <= 2:
                raise RuntimeError(
                    f"测试故障：第 {attempt} 次执行按预期失败"
                )

        # 每次执行都失败
        if "[TEST_ALWAYS_FAIL]" in description:
            raise RuntimeError(
                "测试故障：模拟持续执行失败"
            )

        result = (
            f"测试任务已成功执行。"
            f"标题：{title}；"
            f"任务描述：{description}；"
            f"执行次数：{attempt}"
        )

        print(f"[Worker] 测试任务执行成功：{title}")

        return result

    # ==========================================
    # 第二部分：普通任务交给大模型处理
    # ==========================================

    print(f"[Worker] 正在调用 DeepSeek：{title}")

    system_prompt = """
你是 Personal AI Core 的任务执行助手。

你的职责是：
1. 理解用户提交的任务。
2. 根据自己的知识和推理能力完成任务。
3. 给出清晰、准确、有条理的结果。
4. 如果信息不足，明确指出缺少什么信息。
5. 如果任务超出当前能力范围，诚实说明限制。

重要约束：
- 你目前只能通过文本进行推理和回答。
- 你不能声称自己已经操作服务器、修改文件、
  发送邮件或执行其他外部操作。
- 不要编造执行结果。
- 使用中文回答，除非用户明确要求其他语言。
"""

    user_prompt = f"""
请完成以下任务。

任务标题：
{title}

任务详细描述：
{description}

请直接给出任务执行结果。
"""

    result = await generate_response(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.7,
        max_tokens=3000,
    )

    print(f"[Worker] AI任务执行成功：{title}")

    return result

