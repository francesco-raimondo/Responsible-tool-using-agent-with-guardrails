import os
from pathlib import Path


class Settings:
    """Application settings loaded from environment variables."""

    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "lmstudio")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "http://host.docker.internal:1234/v1")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "lm-studio")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "qwen2.5-7b-instruct")

    SANDBOX_DIR: Path = Path(os.getenv("SANDBOX_DIR", "/code/sandbox"))
    AUDIT_LOG_PATH: Path = Path(os.getenv("AUDIT_LOG_PATH", "/code/logs/audit.jsonl"))


settings = Settings()
