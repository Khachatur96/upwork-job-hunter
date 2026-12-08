from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from typing_extensions import Annotated


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./jobhunter.db"

    # Read from .env here and passed to the SDK explicitly: the SDK itself only looks at
    # real environment variables, not at .env files.
    anthropic_api_key: str | None = None
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "medium"

    profile_dir: Path = Path("./profile")
    chroma_dir: Path = Path("./.chroma")

    job_source: str = "fixture"
    fixture_path: Path = Path("./data/sample_jobs.json")
    upwork_access_token: str | None = None

    min_fixed_budget: float = 50
    min_hourly_rate: float = 20
    max_proposals: int = 10
    min_client_rating: float = 4.5
    min_client_hires: int = 1
    max_job_age_hours: float = 24
    blocked_keywords: Annotated[list[str], NoDecode] = [
        "wordpress", "php", "flutter", "ios", "android",
        "data annotation", "outside upwork", "telegram me", "unpaid trial",
    ]

    draft_min_score: int = 7

    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None

    @field_validator("blocked_keywords", mode="before")
    @classmethod
    def _split_csv(cls, v):
        if isinstance(v, str):
            return [k.strip().lower() for k in v.split(",") if k.strip()]
        return [k.lower() for k in v]


@lru_cache
def get_settings() -> Settings:
    return Settings()
