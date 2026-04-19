from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://mcb:mcb@postgres:5432/mcb"
    REDIS_URL: str = ""

    K2THINK_API_KEY: str = ""
    K2THINK_MODEL: str = "MBZUAI-IFM/K2-Think-v2"
    K2THINK_API_URL: str = "https://api.k2think.ai/v1/chat/completions"
    K2THINK_USE_AGENT: bool = False
    K2THINK_TIMEOUT_SECONDS: float = 12.0
    K2THINK_MAX_RETRIES: int = 1
    K2THINK_MAX_OUTPUT_TOKENS: int = 120
    K2THINK_MAX_CONCURRENT_REQUESTS: int = 3
    SCORE_CACHE_SIZE: int = 4096
    OLLAMA_API_URL: str = "http://localhost:11434/api/chat"
    OLLAMA_VISION_MODEL: str = "gemma4:e4b"
    OLLAMA_VISION_TIMEOUT_SECONDS: float = 8.0
    OLLAMA_VISION_MAX_RETRIES: int = 1
    VISION_MAX_CONCURRENT_REQUESTS: int = 2
    VISION_CONFIDENCE_THRESHOLD: float = 0.5

    # Vision backend selector: "ollama" | "lmstudio" | "gemini".
    # - ollama / lmstudio: local Gemma (no quota, requires a running daemon).
    # - gemini: cloud Gemma via Google's Gemini API (1500 free RPD on Gemma 4).
    VISION_BACKEND: str = "ollama"
    LMSTUDIO_API_URL: str = "http://host.docker.internal:1234/v1/chat/completions"
    LMSTUDIO_VISION_MODEL: str = "lmstudio-community/gemma-4-E4B-it-GGUF"
    LMSTUDIO_API_KEY: str = "lm-studio"
    # Cloud Gemma via Gemini API. {model} is substituted at call time.
    GEMINI_API_KEY: str = ""
    GEMINI_API_URL: str = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    GEMINI_VISION_MODEL: str = "gemma-4-31b-it"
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
