import base64

from app.config import Settings, get_settings
from app.schemas import IngredientAnalysis
from app.services.llm import LLMService


def ensure_vision_model(settings: Settings) -> None:
    model = settings.ai_model.lower()
    base_url = settings.ai_base_url.lower()
    if "dashscope" in base_url and model.startswith("qwen") and "-vl" not in model:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"当前 AI_MODEL={settings.ai_model} 不是通义千问视觉模型，无法识别图片。"
                "请改用 qwen3-vl-plus、qwen-vl-plus 或其他带 VL/视觉能力的模型。"
            ),
        )


def encode_image_bytes(image_bytes: bytes) -> str:
    return base64.b64encode(image_bytes).decode("ascii")


def demo_ingredient_analysis() -> IngredientAnalysis:
    return IngredientAnalysis(
        summary="图片中包含适合家常烹饪的蔬菜、蛋白质和基础配菜。",
        ingredients=[
            {"name": "鸡胸肉", "amount": "约250克", "confidence": 0.86, "note": "适合煎、炒或做低脂餐"},
            {"name": "西兰花", "amount": "约180克", "confidence": 0.82, "note": "颜色新鲜，建议焯水后快炒"},
            {"name": "胡萝卜", "amount": "1根", "confidence": 0.78, "note": "可切片或切丁增加甜味"},
            {"name": "鸡蛋", "amount": "2个", "confidence": 0.73, "note": "可用于增香和补充蛋白质"},
        ],
    )


async def analyze_ingredients(
    image_bytes: bytes,
    content_type: str,
    preference: str,
    llm: LLMService,
    settings: Settings | None = None,
) -> IngredientAnalysis:
    settings = settings or get_settings()
    if settings.demo_mode:
        return demo_ingredient_analysis()
    ensure_vision_model(settings)

    image_base64 = encode_image_bytes(image_bytes)
    prompt = f"""
你是一个专业 AI 私厨助手。请识别图片中的可食用食材，并估算每种食材的分量。
用户偏好：{preference or "无"}

只返回 JSON 对象，格式如下：
{{
  "summary": "一句话概述",
  "ingredients": [
    {{"name": "食材名", "amount": "约多少克/几个/适量", "confidence": 0.0, "note": "状态或备注"}}
  ]
}}

要求：
- confidence 必须是 0 到 1 的数字。
- 不确定的食材也可以列出，但要在 note 中说明。
- 不要返回 Markdown，不要返回解释。
""".strip()

    messages = [
        (
            "user",
            [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{content_type};base64,{image_base64}"},
                },
            ],
        )
    ]
    data = await llm.invoke_json(messages, "修复为 IngredientAnalysis JSON，包含 summary 和 ingredients。")
    return IngredientAnalysis.model_validate(data)
