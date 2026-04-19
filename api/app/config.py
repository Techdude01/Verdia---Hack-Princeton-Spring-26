from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://mcb:mcb@postgres:5432/mcb"
    REDIS_URL: str = "redis://redis:6379/0"

    K2THINK_API_KEY: str = ""
    K2THINK_MODEL: str = "MBZUAI-IFM/K2-Think-v2"
    K2THINK_API_URL: str = "https://api.k2think.ai/v1/chat/completions"
    OLLAMA_API_URL: str = "http://localhost:11434/api/chat"
    OLLAMA_VISION_MODEL: str = "gemma3:4b"
    OLLAMA_VISION_TIMEOUT_SECONDS: float = 8.0
    OLLAMA_VISION_MAX_RETRIES: int = 3
    VISION_CONFIDENCE_THRESHOLD: float = 0.65
    TAVILY_API_KEY: str = ""
    TAVILY_API_URL: str = "https://api.tavily.com/search"

    CLERK_SECRET_KEY: str = ""
    CLERK_JWT_ISSUER: str = ""
    CLERK_JWKS_URL: str = ""

    KNOT_CLIENT_ID: str = ""
    KNOT_SECRET: str = ""
    KNOT_ENV: str = "development"
    KNOT_WEBHOOK_SECRET: str = ""

    DEMO_BASELINE_PREMIUM_CENTS: int = 42000


@lru_cache
def get_settings() -> Settings:
    return Settings()
