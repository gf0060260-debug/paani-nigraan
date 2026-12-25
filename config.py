"""Environment-backed configuration for Paani Nigraan."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _resolve_path(raw: str, default_rel: str) -> Path:
    value = raw.strip() if raw else default_rel
    path = Path(value)
    if not path.is_absolute():
        path = (PROJECT_ROOT / path).resolve()
    return path


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    admin_password: str
    telegram_bot_token: str
    backend_url: str
    database_path: Path
    uploads_dir: Path
    cluster_radius_meters: float
    cluster_window_hours: float
    resolve_confirm_radius_meters: float
    karachi_lat: float
    karachi_lon: float
    heavy_rain_24h_mm: float
    heavy_rain_hourly_mm: float
    weather_cache_seconds: int
    seed_sample_data: bool
    cors_origins: list[str]
    max_upload_bytes: int = 5 * 1024 * 1024


def get_settings() -> Settings:
    origins_raw = os.getenv("CORS_ORIGINS", "*").strip()
    cors_origins = (
        ["*"]
        if origins_raw == "*" or not origins_raw
        else [item.strip() for item in origins_raw.split(",") if item.strip()]
    )
    return Settings(
        admin_password=os.getenv("ADMIN_PASSWORD", "").strip(),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        backend_url=os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/"),
        database_path=_resolve_path(os.getenv("DATABASE_PATH", ""), "data/paani_nigraan.db"),
        uploads_dir=_resolve_path(os.getenv("UPLOADS_DIR", ""), "uploads"),
        cluster_radius_meters=float(os.getenv("CLUSTER_RADIUS_METERS", "200")),
        cluster_window_hours=float(os.getenv("CLUSTER_WINDOW_HOURS", "24")),
        resolve_confirm_radius_meters=float(os.getenv("RESOLVE_CONFIRM_RADIUS_METERS", "500")),
        karachi_lat=float(os.getenv("KARACHI_LAT", "24.8607")),
        karachi_lon=float(os.getenv("KARACHI_LON", "67.0011")),
        heavy_rain_24h_mm=float(os.getenv("HEAVY_RAIN_24H_MM", "15.0")),
        heavy_rain_hourly_mm=float(os.getenv("HEAVY_RAIN_HOURLY_MM", "5.0")),
        weather_cache_seconds=int(os.getenv("WEATHER_CACHE_SECONDS", "900")),
        seed_sample_data=_parse_bool(os.getenv("SEED_SAMPLE_DATA"), True),
        cors_origins=cors_origins,
    )
