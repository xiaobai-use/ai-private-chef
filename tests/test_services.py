import base64

from app.schemas import Ingredient, RecipeCard
from app.services.json_utils import extract_json_object
from app.services.recipe import apply_placeholder_images, demo_recipe_suggestions
from app.services.vision import encode_image_bytes


def test_encode_image_bytes_returns_ascii_base64():
    raw = b"chef-image"
    encoded = encode_image_bytes(raw)
    assert encoded == base64.b64encode(raw).decode("ascii")


def test_extract_json_object_from_fenced_text():
    payload = extract_json_object('```json\n{"ok": true, "items": [1]}\n```')
    assert payload == {"ok": True, "items": [1]}


def test_recipe_suggestions_shape():
    suggestions = demo_recipe_suggestions()
    assert 1 <= len(suggestions.recipes) <= 6
    assert suggestions.recipes[0].image_url.startswith("/static/images/")


def test_apply_placeholder_images_replaces_remote_or_empty_urls():
    recipes = [
        RecipeCard(
            name="测试菜",
            description="描述",
            nutrition="营养",
            difficulty="简单",
            estimated_time="10分钟",
            image_url="",
        )
    ]
    updated = apply_placeholder_images(recipes)
    assert updated[0].image_url.startswith("/static/images/")


def test_ingredient_schema_accepts_valid_data():
    item = Ingredient(name="番茄", amount="2个", confidence=0.9, note="成熟")
    assert item.name == "番茄"
