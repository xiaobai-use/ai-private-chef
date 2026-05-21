from __future__ import annotations

import asyncio
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

from app.config import Settings, get_settings
from app.schemas import Ingredient, RecipeCard
from app.services.recipe import apply_placeholder_images

GENERATED_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "generated"


def _dashscope_api_root(base_url: str) -> str:
    if "dashscope-intl.aliyuncs.com" in base_url:
        return "https://dashscope-intl.aliyuncs.com/api/v1"
    if "dashscope.aliyuncs.com" in base_url:
        return "https://dashscope.aliyuncs.com/api/v1"
    return base_url.rstrip("/").removesuffix("/v1") + "/v1"


def _safe_name(value: str) -> str:
    safe = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff_-]+", "-", value).strip("-")
    return safe[:32] or "dish"


def _extract_image_url(payload: dict) -> str | None:
    choices = payload.get("output", {}).get("choices") or []
    for choice in choices:
        content = choice.get("message", {}).get("content") or []
        for item in content:
            if item.get("type") == "image" and item.get("image"):
                return item["image"]
    return None


def _post_json(url: str, api_key: str, payload: dict, timeout: int = 90) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _download_image(url: str, recipe_name: str) -> str:
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{int(time.time())}-{_safe_name(recipe_name)}-{uuid4().hex[:8]}.png"
    target = GENERATED_DIR / filename
    request = urllib.request.Request(url, headers={"User-Agent": "AIPrivateChef/0.1"})
    with urllib.request.urlopen(request, timeout=90) as response:
        target.write_bytes(response.read())
    return f"/static/generated/{filename}"


def _build_prompt(recipe: RecipeCard, ingredients: list[Ingredient]) -> str:
    ingredient_names = "、".join(item.name for item in ingredients[:8])
    return (
        "真实专业美食摄影，一道刚做好的中式家常菜，"
        f"菜名：{recipe.name}。"
        f"主要食材：{ingredient_names}。"
        f"菜品特点：{recipe.description}。"
        "自然光，餐桌俯拍，食物清晰可见，色泽真实，有食欲，干净背景，"
        "不要文字，不要水印，不要卡通插画，不要夸张摆盘。"
    )


def _generate_one(recipe: RecipeCard, ingredients: list[Ingredient], settings: Settings) -> str | None:
    endpoint = f"{_dashscope_api_root(settings.ai_base_url)}/services/aigc/multimodal-generation/generation"
    payload = {
        "model": settings.image_model,
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [{"text": _build_prompt(recipe, ingredients)}],
                }
            ]
        },
        "parameters": {
            "size": settings.image_size,
            "n": 1,
            "watermark": False,
        },
    }
    response = _post_json(endpoint, settings.ai_api_key, payload)
    image_url = _extract_image_url(response)
    if not image_url:
        raise RuntimeError(f"图片生成接口未返回 image URL：{response}")
    return _download_image(image_url, recipe.name)


async def enrich_recipe_images(
    recipes: list[RecipeCard],
    ingredients: list[Ingredient],
    settings: Settings | None = None,
) -> list[RecipeCard]:
    settings = settings or get_settings()
    if settings.demo_mode or not settings.image_generation_enabled or not settings.ai_api_key:
        return apply_placeholder_images(recipes)

    updated: list[RecipeCard] = []
    for recipe in recipes:
        data = recipe.model_dump()
        try:
            generated_url = await asyncio.to_thread(_generate_one, recipe, ingredients, settings)
            if generated_url:
                data["image_url"] = generated_url
        except (urllib.error.URLError, TimeoutError, RuntimeError, OSError):
            data["image_url"] = ""
        updated.append(RecipeCard.model_validate(data))

    return apply_placeholder_images(updated)
