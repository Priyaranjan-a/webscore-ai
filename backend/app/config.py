from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"
REPORTS_DIR = PROJECT_ROOT / "reports"
ASSETS_DIR = Path(__file__).resolve().parent / "analyzers" / "assets"

SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(PROJECT_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_vision_model: str = "gpt-4o-mini"

    # Performance
    pagespeed_api_key: str = ""

    # Database
    database_url: str = ""

    # Server
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # Security & limits
    max_concurrent_scans: int = 2
    rate_limit_requests: int = 15
    rate_limit_window_seconds: int = 60
    scan_timeout_seconds: int = 120
    cache_ttl_seconds: int = 300
    max_links_to_check: int = 20

    # Playwright
    playwright_browser_channel: str = "chrome"
    playwright_headless: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_database_url(self) -> str:
        if self.database_url and self.database_url.strip():
            return self.database_url.strip()
        db_path = PROJECT_ROOT / "backend" / "webscore.db"
        return f"sqlite:///{db_path.as_posix()}"

    @property
    def is_postgres(self) -> bool:
        return self.effective_database_url.startswith(("postgresql", "postgres"))

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.strip())

    @property
    def pagespeed_key_configured(self) -> bool:
        return bool(self.pagespeed_api_key and self.pagespeed_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
