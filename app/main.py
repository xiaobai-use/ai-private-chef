from __future__ import annotations

from dataclasses import dataclass, field
import asyncio
import json
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import Settings, get_settings
from app.schemas import AnalyzeResponse, Ingredient, RecipeCard, RecipeDetailRequest, RegenerateRecipesRequest
from app.services.llm import LLMService, get_llm_service
from app.services.images import enrich_recipe_images
from app.services.recipe import (
    build_recipe_detail_stream_prompt,
    create_recipe_detail,
    demo_recipe_detail,
    format_demo_recipe_detail,
    suggest_recipes,
)
from app.services.vision import analyze_ingredients

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass
class SessionState:
    ingredients: list[Ingredient] = field(default_factory=list)
    recipes: list[RecipeCard] = field(default_factory=list)
    preference: str = ""


SESSIONS: dict[str, SessionState] = {}

app = FastAPI(title="AI 私厨助手", version="0.1.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request=request, name="index.html", context={})


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze-image", response_model=AnalyzeResponse)
async def analyze_image(
    image: UploadFile = File(...),
    preference: str = Form(default=""),
    settings: Settings = Depends(get_settings),
    llm: LLMService = Depends(get_llm_service),
) -> AnalyzeResponse:
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请上传图片文件。")

    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="图片文件为空。")

    analysis = await analyze_ingredients(image_bytes, image.content_type, preference, llm, settings)
    suggestions = await suggest_recipes(analysis.ingredients, preference, llm, settings)
    suggestions.recipes = await enrich_recipe_images(suggestions.recipes, analysis.ingredients, settings)

    session_id = str(uuid4())
    SESSIONS[session_id] = SessionState(
        ingredients=analysis.ingredients,
        recipes=suggestions.recipes,
        preference=preference,
    )

    return AnalyzeResponse(
        session_id=session_id,
        ingredients=analysis.ingredients,
        recipes=suggestions.recipes,
        assistant_message=suggestions.assistant_message,
    )


@app.post("/api/recipe-detail")
async def recipe_detail(
    payload: RecipeDetailRequest,
    settings: Settings = Depends(get_settings),
    llm: LLMService = Depends(get_llm_service),
):
    session = SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话已失效，请重新上传图片。")

    recipe = next((item for item in session.recipes if item.name == payload.recipe_name), None)
    detail = await create_recipe_detail(
        recipe=recipe,
        ingredients=session.ingredients,
        recipe_name=payload.recipe_name,
        preference=payload.preference or session.preference,
        llm=llm,
        settings=settings,
    )
    return detail


@app.post("/api/regenerate-recipes", response_model=AnalyzeResponse)
async def regenerate_recipes(
    payload: RegenerateRecipesRequest,
    settings: Settings = Depends(get_settings),
    llm: LLMService = Depends(get_llm_service),
) -> AnalyzeResponse:
    session = SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话已失效，请重新上传图片。")

    if not payload.ingredients:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请至少保留一种食材。")

    session.ingredients = payload.ingredients
    session.preference = payload.preference or session.preference
    suggestions = await suggest_recipes(session.ingredients, session.preference, llm, settings)
    suggestions.recipes = await enrich_recipe_images(suggestions.recipes, session.ingredients, settings)
    session.recipes = suggestions.recipes

    return AnalyzeResponse(
        session_id=payload.session_id,
        ingredients=session.ingredients,
        recipes=session.recipes,
        assistant_message=suggestions.assistant_message,
    )


def stream_event(event: str, data: str | dict) -> str:
    payload = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return json.dumps({"event": event, "data": payload}, ensure_ascii=False) + "\n"


@app.post("/api/recipe-detail-stream")
async def recipe_detail_stream(
    payload: RecipeDetailRequest,
    settings: Settings = Depends(get_settings),
    llm: LLMService = Depends(get_llm_service),
):
    session = SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话已失效，请重新上传图片。")

    recipe = next((item for item in session.recipes if item.name == payload.recipe_name), None)
    preference = payload.preference or session.preference

    async def generate():
        yield stream_event("thinking", "正在整理这道菜的做法...")

        if settings.demo_mode:
            detail = demo_recipe_detail(payload.recipe_name, recipe.image_url if recipe else None)
            text = format_demo_recipe_detail(detail)
            for char in text:
                yield stream_event("token", char)
                await asyncio.sleep(0.01)
            yield stream_event("done", "")
            return

        prompt = build_recipe_detail_stream_prompt(recipe, session.ingredients, payload.recipe_name, preference)
        try:
            async for token in llm.stream([("user", prompt)]):
                yield stream_event("token", token)
            yield stream_event("done", "")
        except Exception as exc:
            yield stream_event("error", f"生成做法失败：{exc}")

    return StreamingResponse(generate(), media_type="application/x-ndjson")
