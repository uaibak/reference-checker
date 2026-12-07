from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    project_root: Path = Path(__file__).resolve().parents[2]
    database_path: Path = project_root / "data" / "reference_checker.db"
    database_url: str | None = None

    app_env: str = "local"  # local | test | staging | prod
    source_mode: str = "live"  # live | replay | fake
    wsc_adapter: str | None = None  # overrides source_mode for WSC
    scholar_adapter: str | None = None  # overrides source_mode for Scholar
    fixtures_dir: Path = project_root / "evaluation" / "fixtures"

    request_timeout_seconds: float = 25.0
    request_delay_seconds: float = 1.5
    max_retries: int = 2
    retry_backoff_seconds: float = 1.0
    max_results_per_query: int = 25
    max_wsc_pages: int = 2
    cache_ttl_hours: int = 24

    wsc_base_url: str = "https://wsc.nmbe.ch"
    wsc_use_playwright: bool = False

    crossref_base_url: str = "https://api.crossref.org"
    crossref_mailto: str | None = None
    openalex_base_url: str = "https://api.openalex.org"
    openalex_mailto: str | None = None

    datacite_base_url: str = "https://api.datacite.org"
    semantic_scholar_base_url: str = "https://api.semanticscholar.org/graph/v1"
    semantic_scholar_api_key: str | None = None

    # Google Scholar: an authorized provider key is required by default.
    scholar_provider: str = "none"  # none | serpapi | serper | direct
    scholar_api_key: str | None = None
    scholar_api_url: str | None = None
    scholar_allow_direct_browser: bool = False
    scholar_country: str = "us"
    scholar_language: str = "en"

    title_very_strong: float = 98.0
    title_strong: float = 90.0
    title_possible: float = 75.0

    calibration_path: Path = project_root / "evaluation" / "results" / "calibration.json"
    apply_calibration: bool = True

    llm_api_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"


@lru_cache
def get_settings() -> Settings:
    return Settings()
