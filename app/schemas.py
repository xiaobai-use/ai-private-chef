from typing import Literal

from pydantic import BaseModel, Field


class Ingredient(BaseModel):
    name: str = Field(..., description="食材名称")
    amount: str = Field(..., description="估算重量、体积或数量")
    confidence: float = Field(..., ge=0, le=1, description="识别置信度")
    note: str = Field(default="", description="成熟度、状态或不确定信息")


class IngredientAnalysis(BaseModel):
    ingredients: list[Ingredient]
    summary: str = Field(default="", description="图片中食材整体概述")


class NutritionInfo(BaseModel):
    calories: str = Field(default="", description="热量，例如 420 kcal/份")
    protein: str = Field(default="", description="蛋白质")
    fat: str = Field(default="", description="脂肪")
    carbs: str = Field(default="", description="碳水")
    fiber: str = Field(default="", description="膳食纤维")
    highlight: str = Field(default="", description="营养亮点")


class RecipeCard(BaseModel):
    name: str
    description: str
    nutrition: NutritionInfo | str
    difficulty: Literal["简单", "中等", "较难"]
    estimated_time: str
    image_url: str


class RecipeSuggestions(BaseModel):
    recipes: list[RecipeCard] = Field(..., min_length=1, max_length=6)
    assistant_message: str


class RecipeDetailRequest(BaseModel):
    session_id: str
    recipe_name: str
    preference: str = ""


class RegenerateRecipesRequest(BaseModel):
    session_id: str
    ingredients: list[Ingredient]
    preference: str = ""


class RecipeDetail(BaseModel):
    name: str
    servings: str
    nutrition: NutritionInfo | str
    difficulty: Literal["简单", "中等", "较难"]
    estimated_time: str
    ingredients: list[str]
    steps: list[str]
    heat_tips: str
    seasoning_tips: str
    alternatives: list[str]
    image_url: str


class AnalyzeResponse(BaseModel):
    session_id: str
    ingredients: list[Ingredient]
    recipes: list[RecipeCard]
    assistant_message: str


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class ApiError(BaseModel):
    detail: str
