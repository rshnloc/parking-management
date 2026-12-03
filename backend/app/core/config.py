"""Application configuration loaded from environment variables with safe non-secret defaults."""

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings for the multi-floor parking management server."""

    model_config = SettingsConfigDict(
        env_prefix="STRATAPARK_",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "StrataPark Multi-Floor Parking Management"
    app_version: str = "1.0.0"
    facility_code: str = "FAC-CENTRAL-01"
    facility_name: str = "StrataPark Central Hub"
    currency: str = "USD"
    database_url: str = f"sqlite:///{BASE_DIR / 'stratapark.db'}"
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    grace_period_minutes: int = 15
    lost_ticket_fee: float = 45.0
    daily_max_fee: float = 38.0
    ev_tariff_per_kwh: float = 0.34
    surge_occupancy_threshold: float = 0.80
    surge_multiplier: float = 1.35
    peak_hours_start: int = 8
    peak_hours_end: int = 19
    peak_multiplier: float = 1.25
    simulation_tick_seconds: float = 4.0
    auto_seed_on_startup: bool = True


settings = Settings()
