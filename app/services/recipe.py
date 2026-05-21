from app.config import Settings, get_settings
from app.schemas import Ingredient, NutritionInfo, RecipeCard, RecipeDetail, RecipeSuggestions
from app.services.llm import LLMService


PLACEHOLDER_IMAGES = [
    "/static/images/dish-placeholder-1.svg",
    "/static/images/dish-placeholder-2.svg",
    "/static/images/dish-placeholder-3.svg",
    "/static/images/dish-placeholder-4.svg",
]


def apply_placeholder_images(recipes: list[RecipeCard]) -> list[RecipeCard]:
    updated: list[RecipeCard] = []
    for index, recipe in enumerate(recipes):
        data = recipe.model_dump()
        if not data.get("image_url") or data["image_url"].startswith("http"):
            data["image_url"] = PLACEHOLDER_IMAGES[index % len(PLACEHOLDER_IMAGES)]
        updated.append(RecipeCard.model_validate(data))
    return updated


def normalize_nutrition(value: NutritionInfo | str) -> NutritionInfo:
    if isinstance(value, NutritionInfo):
        return value
    return NutritionInfo(highlight=value)


def normalize_recipe_cards(recipes: list[RecipeCard]) -> list[RecipeCard]:
    normalized: list[RecipeCard] = []
    for recipe in recipes:
        data = recipe.model_dump()
        data["nutrition"] = normalize_nutrition(recipe.nutrition).model_dump()
        normalized.append(RecipeCard.model_validate(data))
    return normalized


def demo_recipe_suggestions() -> RecipeSuggestions:
    recipes = [
        {
            "name": "西兰花鸡胸肉轻食碗",
            "description": "高蛋白、低油脂，适合午餐或减脂晚餐。",
            "nutrition": {
                "calories": "约420 kcal/份",
                "protein": "约38g",
                "fat": "约12g",
                "carbs": "约32g",
                "fiber": "约7g",
                "highlight": "高蛋白、低脂，膳食纤维丰富。",
            },
            "difficulty": "简单",
            "estimated_time": "25分钟",
            "image_url": PLACEHOLDER_IMAGES[0],
        },
        {
            "name": "胡萝卜鸡蛋炒鸡丁",
            "description": "口味温和，颜色明亮，适合家常快手菜。",
            "nutrition": {
                "calories": "约510 kcal/份",
                "protein": "约34g",
                "fat": "约22g",
                "carbs": "约28g",
                "fiber": "约5g",
                "highlight": "优质蛋白充足，含胡萝卜素。",
            },
            "difficulty": "简单",
            "estimated_time": "20分钟",
            "image_url": PLACEHOLDER_IMAGES[1],
        },
        {
            "name": "鸡肉蔬菜蛋花汤",
            "description": "清淡暖胃，能充分利用边角食材。",
            "nutrition": {
                "calories": "约330 kcal/份",
                "protein": "约30g",
                "fat": "约10g",
                "carbs": "约18g",
                "fiber": "约4g",
                "highlight": "清淡低脂，水分和蛋白质充足。",
            },
            "difficulty": "中等",
            "estimated_time": "30分钟",
            "image_url": PLACEHOLDER_IMAGES[2],
        },
    ]
    return RecipeSuggestions(
        assistant_message="我识别到这些食材适合做清爽、高蛋白的家常菜。可以先选一道，我再展开详细步骤。",
        recipes=[RecipeCard.model_validate(item) for item in recipes],
    )


async def suggest_recipes(
    ingredients: list[Ingredient],
    preference: str,
    llm: LLMService,
    settings: Settings | None = None,
) -> RecipeSuggestions:
    settings = settings or get_settings()
    if settings.demo_mode:
        return demo_recipe_suggestions()

    ingredient_text = "\n".join(
        f"- {item.name}: {item.amount}, 置信度 {item.confidence:.2f}, {item.note}" for item in ingredients
    )
    prompt = f"""
你是 AI 私厨助手。根据识别出的食材生成 3 到 6 道可选菜谱。

食材：
{ingredient_text}

用户偏好：{preference or "无"}

只返回 JSON 对象，格式如下：
{{
  "assistant_message": "自然的对话回复",
  "recipes": [
    {{
      "name": "菜名",
      "description": "一句话介绍",
      "nutrition": {{
        "calories": "热量，例如 420 kcal/份",
        "protein": "蛋白质，例如 32g",
        "fat": "脂肪，例如 12g",
        "carbs": "碳水，例如 38g",
        "fiber": "膳食纤维，例如 6g",
        "highlight": "一句话营养亮点"
      }},
      "difficulty": "简单|中等|较难",
      "estimated_time": "预计时间",
      "image_url": ""
    }}
  ]
}}

要求：
- recipes 数量为 3 到 6。
- image_url 可以为空，系统会补本地占位图。
- nutrition 必须是对象，字段都用简短中文字符串，无法精确时用“约”。
- 不要返回 Markdown，不要返回解释。
""".strip()
    data = await llm.invoke_json([("user", prompt)], "修复为 RecipeSuggestions JSON，包含 assistant_message 和 recipes。")
    suggestions = RecipeSuggestions.model_validate(data)
    suggestions.recipes = normalize_recipe_cards(suggestions.recipes)
    suggestions.recipes = apply_placeholder_images(suggestions.recipes)
    return suggestions


def demo_recipe_detail(recipe_name: str, image_url: str | None = None) -> RecipeDetail:
    return RecipeDetail(
        name=recipe_name,
        servings="1-2人份",
        nutrition=NutritionInfo(
            calories="约420-520 kcal/份",
            protein="约35g",
            fat="约14g",
            carbs="约36g",
            fiber="约7g",
            highlight="蛋白质较高，搭配蔬菜后膳食纤维充足。",
        ),
        difficulty="简单",
        estimated_time="25分钟",
        ingredients=["鸡胸肉约250克", "西兰花约180克", "胡萝卜半根", "鸡蛋1个", "生抽、黑胡椒、盐少许"],
        steps=[
            "鸡胸肉切丁，用少量生抽、黑胡椒和盐腌制10分钟。",
            "西兰花掰小朵焯水1分钟，胡萝卜切薄片备用。",
            "锅中少油加热，先把鸡丁煎到表面变白并微微上色。",
            "加入胡萝卜和西兰花快炒，最后淋入打散的鸡蛋翻炒成型。",
            "尝味后补少量盐或生抽，关火装盘。",
        ],
        heat_tips="鸡胸肉用中火煎，蔬菜下锅后改大火快炒，避免出水过多。",
        seasoning_tips="减脂口味可少油少盐；想更香可以加蒜末或少量蚝油。",
        alternatives=["鸡胸肉可换成虾仁或豆腐", "西兰花可换成芦笋、菠菜或青椒", "不吃鸡蛋时可省略并增加蔬菜量"],
        image_url=image_url or PLACEHOLDER_IMAGES[0],
    )


async def create_recipe_detail(
    recipe: RecipeCard | None,
    ingredients: list[Ingredient],
    recipe_name: str,
    preference: str,
    llm: LLMService,
    settings: Settings | None = None,
) -> RecipeDetail:
    settings = settings or get_settings()
    if settings.demo_mode:
        return demo_recipe_detail(recipe_name, recipe.image_url if recipe else None)

    ingredient_text = "\n".join(f"- {item.name}: {item.amount}, {item.note}" for item in ingredients)
    recipe_text = recipe.model_dump_json(ensure_ascii=False) if recipe else recipe_name
    prompt = f"""
你是 AI 私厨助手。请为用户选择的菜品生成详细做法。

用户选择：{recipe_name}
菜谱卡片：{recipe_text}
可用食材：
{ingredient_text}
用户偏好：{preference or "无"}

只返回 JSON 对象，格式如下：
{{
  "name": "菜名",
  "servings": "几人份",
  "nutrition": {{
    "calories": "热量",
    "protein": "蛋白质",
    "fat": "脂肪",
    "carbs": "碳水",
    "fiber": "膳食纤维",
    "highlight": "营养亮点"
  }},
  "difficulty": "简单|中等|较难",
  "estimated_time": "预计时间",
  "ingredients": ["具体食材和用量"],
  "steps": ["步骤1", "步骤2"],
  "heat_tips": "火候提示",
  "seasoning_tips": "调味提示",
  "alternatives": ["替代方案"],
  "image_url": "{recipe.image_url if recipe else ""}"
}}

要求：
- 步骤必须清晰可操作。
- 尽量使用已识别食材，不足的基础调料可以补充。
- 不要返回 Markdown，不要返回解释。
""".strip()
    data = await llm.invoke_json([("user", prompt)], "修复为 RecipeDetail JSON。")
    detail = RecipeDetail.model_validate(data)
    if isinstance(detail.nutrition, str):
        detail.nutrition = normalize_nutrition(detail.nutrition)
    if recipe and not detail.image_url:
        detail.image_url = recipe.image_url
    return detail


def build_recipe_detail_stream_prompt(
    recipe: RecipeCard | None,
    ingredients: list[Ingredient],
    recipe_name: str,
    preference: str,
) -> str:
    ingredient_text = "\n".join(f"- {item.name}: {item.amount}, {item.note}" for item in ingredients)
    if recipe:
        recipe_data = recipe.model_dump()
        recipe_data["nutrition"] = normalize_nutrition(recipe.nutrition).model_dump()
        recipe_text = str(recipe_data)
    else:
        recipe_text = recipe_name
    return f"""
你是 AI 私厨助手。用户已经选择一道菜，请直接用中文输出详细做法。

用户选择：{recipe_name}
菜谱卡片：{recipe_text}
可用食材：
{ingredient_text}
用户偏好：{preference or "无"}

输出要求：
- 不要返回 JSON。
- 使用清晰的小标题：营养估算、食材用量、详细步骤、火候提示、调味建议、替代方案。
- 详细步骤用 1. 2. 3. 编号。
- 尽量使用已识别食材，不足的基础调料可以补充。
- 语气自然，像私厨在对用户边讲边做。
""".strip()


def format_demo_recipe_detail(detail: RecipeDetail) -> str:
    ingredients = "\n".join(f"- {item}" for item in detail.ingredients)
    steps = "\n".join(f"{index}. {step}" for index, step in enumerate(detail.steps, start=1))
    alternatives = "\n".join(f"- {item}" for item in detail.alternatives)
    nutrition = normalize_nutrition(detail.nutrition)
    return f"""
## {detail.name}

营养估算：
- 热量：{nutrition.calories}
- 蛋白质：{nutrition.protein}
- 脂肪：{nutrition.fat}
- 碳水：{nutrition.carbs}
- 膳食纤维：{nutrition.fiber}
- 亮点：{nutrition.highlight}
难易程度：{detail.difficulty}
预计时间：{detail.estimated_time}
份量：{detail.servings}

食材用量：
{ingredients}

详细步骤：
{steps}

火候提示：{detail.heat_tips}

调味建议：{detail.seasoning_tips}

替代方案：
{alternatives}
""".strip()
