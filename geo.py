"""Geospatial utilities, Karachi area lookup, and priority scoring."""

from __future__ import annotations

import math

EARTH_RADIUS_METERS = 6_371_000.0

KARACHI_AREAS: list[tuple[str, float, float]] = [
    ("Gulshan-e-Iqbal", 24.9180, 67.0971),
    ("Gulistan-e-Johar", 24.9207, 67.1342),
    ("Clifton", 24.8138, 67.0300),
    ("DHA", 24.8045, 67.0645),
    ("North Nazimabad", 24.9372, 67.0422),
    ("Nazimabad", 24.9107, 67.0311),
    ("Saddar", 24.8591, 67.0247),
    ("PECHS", 24.8719, 67.0595),
    ("Bahadurabad", 24.8824, 67.0694),
    ("Korangi", 24.8355, 67.1319),
    ("Malir", 24.8934, 67.1947),
    ("Shahrah-e-Faisal", 24.8673, 67.0811),
    ("Lyari", 24.8679, 66.9949),
    ("Federal B Area", 24.9317, 67.0715),
    ("Orangi Town", 24.9462, 66.9885),
    ("Tariq Road", 24.8732, 67.0566),
    ("Defence View", 24.8364, 67.0772),
    ("Karsaz", 24.8788, 67.0882),
]

KARACHI_AREA_NAMES: list[str] = sorted(name for name, _, _ in KARACHI_AREAS)

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "open": {"in_progress"},
    "in_progress": {"resolved"},
    "resolved": set(),
}


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in meters between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_METERS * c


def nearest_karachi_area(lat: float, lon: float) -> str:
    """Return the closest named Karachi area label for the given coordinates."""
    best_name = "Karachi"
    best_dist = float("inf")
    for name, area_lat, area_lon in KARACHI_AREAS:
        dist = haversine_meters(lat, lon, area_lat, area_lon)
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def compute_priority_score(confirmations: int, age_hours: float) -> float:
    """Score incidents so more unique confirmations and older issues rank higher."""
    safe_confirmations = max(0, confirmations)
    safe_age = max(0.0, age_hours)
    return round((safe_confirmations * 10.0) + (safe_age * 0.5), 2)
