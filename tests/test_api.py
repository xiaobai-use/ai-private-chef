from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from app.services.llm import LLMService, get_llm_service


def override_settings() -> Settings:
    return Settings(DEMO_MODE=True)


def override_llm() -> LLMService:
    return LLMService(override_settings())


app.dependency_overrides[get_settings] = override_settings
app.dependency_overrides[get_llm_service] = override_llm
client = TestClient(app)


def test_index_returns_page():
    response = client.get("/")
    assert response.status_code == 200
    assert "AI 私厨助手" in response.text


def test_analyze_image_returns_ingredients_and_recipes():
    response = client.post(
        "/api/analyze-image",
        data={"preference": "清淡"},
        files={"image": ("food.png", b"not-a-real-image-but-valid-upload", "image/png")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["session_id"]
    assert data["ingredients"]
    assert data["recipes"]


def test_analyze_image_rejects_non_image():
    response = client.post(
        "/api/analyze-image",
        files={"image": ("food.txt", b"text", "text/plain")},
    )
    assert response.status_code == 400


def test_recipe_detail_returns_steps():
    analyze = client.post(
        "/api/analyze-image",
        files={"image": ("food.png", b"bytes", "image/png")},
    ).json()
    recipe_name = analyze["recipes"][0]["name"]
    response = client.post(
        "/api/recipe-detail",
        json={"session_id": analyze["session_id"], "recipe_name": recipe_name},
    )
    assert response.status_code == 200
    assert response.json()["steps"]
