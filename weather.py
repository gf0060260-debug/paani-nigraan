"""Open-Meteo weather client and heavy-rain flood risk assessment for Karachi."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from backend.config import Settings

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
KARACHI_TZ = timezone(timedelta(hours=5))

_weather_cache: dict[tuple[float, float], tuple[float, dict[str, Any]]] = {}


def clear_weather_cache() -> None:
    """Clear in-memory Open-Meteo response cache (useful for tests)."""
    _weather_cache.clear()


def _parse_open_meteo_payload(payload: dict[str, Any], settings: Settings) -> dict[str, Any]:
    hourly = payload.get("hourly") or {}
    times: list[str] = hourly.get("time") or []
    precip_values: list[float] = [
        float(v) if v is not None else 0.0 for v in (hourly.get("precipitation") or [])
    ]
    rain_values: list[float] = [
        float(v) if v is not None else 0.0 for v in (hourly.get("rain") or [])
    ]
    prob_values: list[int] = [
        int(v) if v is not None else 0 for v in (hourly.get("precipitation_probability") or [])
    ]

    # Pick the next 24 hourly slots starting at the current Karachi hour (PKT = UTC+5)
    start_idx = 0
    if times:
        now_karachi_prefix = datetime.now(KARACHI_TZ).strftime("%Y-%m-%dT%H")
        for idx, ts in enumerate(times):
            if ts[:13] >= now_karachi_prefix:
                start_idx = idx
                break

    window_end = start_idx + 24
    combined: list[float] = []
    max_len = max(len(precip_values), len(rain_values))
    for i in range(start_idx, min(window_end, max_len)):
        p = precip_values[i] if i < len(precip_values) else 0.0
        r = rain_values[i] if i < len(rain_values) else 0.0
        combined.append(max(p, r))

    window_probs = prob_values[start_idx : min(window_end, len(prob_values))]

    rain_next_24h = round(sum(combined), 2)
    max_hourly = round(max(combined, default=0.0), 2)
    max_prob = max(window_probs, default=0)

    heavy_rain = (
        rain_next_24h >= settings.heavy_rain_24h_mm
        or max_hourly >= settings.heavy_rain_hourly_mm
    )
    if heavy_rain:
        risk_level = "high"
    elif rain_next_24h >= (settings.heavy_rain_24h_mm * 0.35) or max_prob >= 55:
        risk_level = "moderate"
    else:
        risk_level = "low"

    return {
        "is_live": True,
        "source": "open-meteo",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "rain_next_24h_mm": rain_next_24h,
        "max_hourly_mm": max_hourly,
        "max_probability_pct": max_prob,
        "heavy_rain": heavy_rain,
        "risk_level": risk_level,
    }


async def get_weather_summary(
    settings: Settings,
    simulate_heavy_rain: bool = False,
    http_client: Optional[httpx.AsyncClient] = None,
) -> dict[str, Any]:
    """Fetch Karachi precipitation forecast from Open-Meteo with caching and fallback."""
    if simulate_heavy_rain:
        return {
            "city": "Karachi",
            "lat": settings.karachi_lat,
            "lon": settings.karachi_lon,
            "is_live": False,
            "is_simulated": True,
            "source": "simulated-demo",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "rain_next_24h_mm": round(max(settings.heavy_rain_24h_mm * 2.1, 32.0), 1),
            "max_hourly_mm": round(max(settings.heavy_rain_hourly_mm * 2.2, 11.0), 1),
            "max_probability_pct": 90,
            "threshold_24h_mm": settings.heavy_rain_24h_mm,
            "threshold_hourly_mm": settings.heavy_rain_hourly_mm,
            "heavy_rain": True,
            "risk_level": "high",
            "headline_en": "Demo Alert: Heavy rain simulated — past flooding areas marked High Risk.",
            "headline_ru": "Demo Alert: Tez barish ka andaza (sample) — purani sailaab jaghein Zyada Khatra hain.",
        }

    cache_key = (round(settings.karachi_lat, 4), round(settings.karachi_lon, 4))
    cached = _weather_cache.get(cache_key)
    now_mono = time.monotonic()
    if cached and (now_mono - cached[0]) < settings.weather_cache_seconds:
        base = dict(cached[1])
    else:
        params = {
            "latitude": settings.karachi_lat,
            "longitude": settings.karachi_lon,
            "hourly": "precipitation,rain,precipitation_probability",
            "forecast_days": 2,
            "timezone": "Asia/Karachi",
        }
        try:
            if http_client is not None:
                resp = await http_client.get(OPEN_METEO_URL, params=params)
            else:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(OPEN_METEO_URL, params=params)
            resp.raise_for_status()
            base = _parse_open_meteo_payload(resp.json(), settings)
            _weather_cache[cache_key] = (now_mono, base)
        except Exception:
            base = {
                "is_live": False,
                "source": "fallback-unavailable",
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "rain_next_24h_mm": 0.0,
                "max_hourly_mm": 0.0,
                "max_probability_pct": 0,
                "heavy_rain": False,
                "risk_level": "low",
            }

    if base["heavy_rain"]:
        headline_en = (
            f"Heavy rain forecast ({base['rain_next_24h_mm']} mm / 24h) — "
            "past flooding spots marked High Risk."
        )
        headline_ru = (
            f"Tez barish ka imkaan ({base['rain_next_24h_mm']} mm / 24 ghante) — "
            "purani sailaab jaghein Zyada Khatra hain."
        )
    elif base["source"] == "fallback-unavailable":
        headline_en = "Weather feed temporarily unavailable. Showing saved reports normally."
        headline_ru = "Mausam ka data abhi available nahi. Reports normal show ho rahi hain."
    elif base["risk_level"] == "moderate":
        headline_en = (
            f"Light to moderate rain possible ({base['rain_next_24h_mm']} mm / 24h, "
            f"{base['max_probability_pct']}% chance)."
        )
        headline_ru = (
            f"Halki ya darmiyani barish ka imkaan ({base['rain_next_24h_mm']} mm / 24 ghante, "
            f"{base['max_probability_pct']}%)."
        )
    else:
        headline_en = (
            f"No heavy rain forecast ({base['rain_next_24h_mm']} mm / 24h). "
            "Flood risk is currently low."
        )
        headline_ru = (
            f"Tez barish ka imkaan nahi ({base['rain_next_24h_mm']} mm / 24 ghante). "
            "Abhi sailaab ka khatra kam hai."
        )

    return {
        "city": "Karachi",
        "lat": settings.karachi_lat,
        "lon": settings.karachi_lon,
        "is_simulated": False,
        "threshold_24h_mm": settings.heavy_rain_24h_mm,
        "threshold_hourly_mm": settings.heavy_rain_hourly_mm,
        "headline_en": headline_en,
        "headline_ru": headline_ru,
        **base,
    }
