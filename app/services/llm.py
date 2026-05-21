from functools import cached_property
from collections.abc import AsyncIterator
from typing import Any

from fastapi import HTTPException, status
from langchain_openai import ChatOpenAI

from app.config import Settings, get_settings
from app.services.json_utils import extract_json_object


class LLMService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @cached_property
    def chat_model(self) -> ChatOpenAI:
        if not self.settings.ai_api_key and not self.settings.demo_mode:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="缺少 AI_API_KEY。请在 .env 中配置模型密钥，或设置 DEMO_MODE=true 进行演示。",
            )

        return ChatOpenAI(
            model=self.settings.ai_model,
            api_key=self.settings.ai_api_key,
            base_url=self.settings.ai_base_url,
            temperature=self.settings.ai_temperature,
        )

    async def invoke(self, messages: list[Any]) -> str:
        response = await self.chat_model.ainvoke(messages)
        content = response.content
        if isinstance(content, str):
            return content
        return str(content)

    async def stream(self, messages: list[Any]) -> AsyncIterator[str]:
        async for chunk in self.chat_model.astream(messages):
            content = chunk.content
            if isinstance(content, str) and content:
                yield content
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("text"):
                        yield str(item["text"])

    async def invoke_json(self, messages: list[Any], repair_instruction: str) -> dict[str, Any]:
        raw = await self.invoke(messages)
        try:
            return extract_json_object(raw)
        except Exception:
            repair_messages = [
                ("system", "你是严格的 JSON 修复器，只返回合法 JSON 对象，不要解释。"),
                (
                    "user",
                    f"{repair_instruction}\n\n以下内容不是合法 JSON，请修复为满足要求的 JSON 对象：\n{raw}",
                ),
            ]
            repaired = await self.invoke(repair_messages)
            return extract_json_object(repaired)


def get_llm_service() -> LLMService:
    return LLMService()
