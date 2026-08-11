from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")
    app_env: str = "development"
    assistant_mode: Literal["deterministic", "ollama", "openai_compatible"] = "deterministic"
    database_url: str = "sqlite:///database/assistant_demo.db"
    assistant_history_database_url: str = "sqlite:///database/assistant_history.db"
    max_query_rows: int = Field(default=1000, ge=1, le=10_000)
    query_timeout_seconds: int = Field(default=15, ge=1, le=300)
    enable_query_history: bool = True
    show_generated_sql: bool = True
    default_currency: str = "USD"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = ""
    ollama_timeout_seconds: int = 60
    ai_base_url: str = ""
    ai_api_key: SecretStr = SecretStr("")
    ai_model: str = ""
    ai_timeout_seconds: int = 60
    log_level: str = "INFO"
    log_dir: Path = Path("logs")

    @field_validator("default_currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("DEFAULT_CURRENCY debe ser un código ISO de tres letras")
        return value

    def resolved_database_url(self, history: bool = False) -> str:
        url = self.assistant_history_database_url if history else self.database_url
        prefix = "sqlite:///"
        if url.startswith(prefix) and not Path(url[len(prefix):]).is_absolute():
            return prefix + str((PROJECT_ROOT / url[len(prefix):]).resolve()).replace("\\", "/")
        return url

    def safe_diagnostics(self) -> dict[str, object]:
        return {"app_env": self.app_env, "assistant_mode": self.assistant_mode,
                "database_driver": self.database_url.split(":", 1)[0],
                "max_query_rows": self.max_query_rows, "query_timeout_seconds": self.query_timeout_seconds,
                "history_enabled": self.enable_query_history,
                "model": self.ollama_model if self.assistant_mode == "ollama" else self.ai_model}

@lru_cache
def get_settings() -> Settings:
    return Settings()
