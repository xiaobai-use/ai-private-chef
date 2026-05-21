from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ai_base_url: str = Field(default="https://your-provider.example.com/v1", alias="AI_BASE_URL")
    ai_api_key: str = Field(default="", alias="AI_API_KEY")
    ai_model: str = Field(default="your-vision-chat-model", alias="AI_MODEL")
    ai_temperature: float = Field(default=0.35, alias="AI_TEMPERATURE")
    image_generation_enabled: bool = Field(default=True, alias="IMAGE_GENERATION_ENABLED")
    image_model: str = Field(default="wan2.7-image", alias="IMAGE_MODEL")
    image_size: str = Field(default="1K", alias="IMAGE_SIZE")
    demo_mode: bool = Field(default=False, alias="DEMO_MODE")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
