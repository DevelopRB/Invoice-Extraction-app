"""Runtime configuration. Secrets stay in the environment, never in the frontend."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_key: str = ""
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'data' / 'invoices.db').as_posix()}"
    upload_dir: str = str(BACKEND_ROOT / "data" / "uploads")
    export_dir: str = str(BACKEND_ROOT / "data" / "exports")
    max_upload_mb: int = 25
    max_files: int = 40
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    tesseract_cmd: str = ""
    sync_processing: bool = False
    sample_pdf: str = str(REPO_ROOT / "samples" / "vellichorbindings-4276859948.pdf")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
