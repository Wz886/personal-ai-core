
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI


# 加载项目根目录下的 .env 文件
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class LLMConfigError(Exception):
    """大模型配置错误"""
    pass


def create_client() -> AsyncOpenAI:
    """创建大模型 API 客户端"""

    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")

    if not api_key:
        raise LLMConfigError("没有配置 LLM_API_KEY，请检查 .env 文件")

    return AsyncOpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=60.0,
        max_retries=2,
    )


async def generate_response(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.7,
    max_tokens: int = 2000,
) -> str:
    """
    调用大模型生成文本。

    参数：
        system_prompt: 系统提示词
        user_prompt: 用户输入
        temperature: 生成随机性
        max_tokens: 最大生成 Token 数

    返回：
        AI 生成的文本
    """

    model = os.getenv("LLM_MODEL", "deepseek-chat")

    client = create_client()

    try:
        response = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )

        content = response.choices[0].message.content

        if not content:
            raise RuntimeError("大模型返回了空内容")

        return content.strip()

    finally:
        await client.close()
