"""Global configuration loaded from environment variables."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_env: str = Field(default="development")
    app_debug: bool = Field(default=True)
    app_log_level: str = Field(default="INFO")

    # FastAPI
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)

    # FastMCP
    mcp_host: str = Field(default="0.0.0.0")
    mcp_port: int = Field(default=8001)

    # LLM — provider API keys
    openai_api_key: str = Field(default="")
    google_api_key: str = Field(default="")
    anthropic_api_key: str = Field(default="")

    # LLM — tier configuration
    # Each tier maps to a (provider, model) pair configurable via environment
    # variables, so switching providers requires only a .env change.
    #
    # Supported providers: "openai" | "google_genai" | "anthropic"
    #
    # ADVANCED  — complex multi-step reasoning, agent loops
    llm_advanced_provider: str = Field(default="google_genai")
    llm_advanced_model: str = Field(default="gemini-2.5-pro-preview-03-25")
    # STANDARD  — structured outputs, moderate-complexity tasks
    llm_standard_provider: str = Field(default="google_genai")
    llm_standard_model: str = Field(default="gemini-2.0-flash")
    # EFFICIENT — high-frequency, low-cost tasks: summaries, simple classification
    llm_efficient_provider: str = Field(default="google_genai")
    llm_efficient_model: str = Field(default="gemini-2.0-flash-lite")

    # Database
    database_url: str = Field(default="sqlite+aiosqlite:///./fiserver_dev.db")

    # Cache
    redis_url: str = Field(default="redis://localhost:6379/0")

    # External APIs
    binance_api_key: str = Field(default="")
    binance_api_secret: str = Field(default="")
    coingecko_api_key: str = Field(default="")

    # News APIs
    newsapi_key: str = Field(default="")
    cryptopanic_api_key: str = Field(default="")
    cryptopanic_use_free_tier: bool = Field(
        default=True,
        description="True → use free-tier endpoint (/api/free/v1/), False → pro (/api/v1/)",
    )

    # Celery
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/1")
    celery_news_fetch_interval: int = Field(
        default=300, description="How often (seconds) to fetch news via Beat."
    )


settings = Settings()
