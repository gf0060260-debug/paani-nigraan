"""SQLite persistence layer with clustering, deduplication, priority, and tanker queries."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from backend.config import Settings
from backend.geo import (
    ALLOWED_STATUS_TRANSITIONS,
    KARACHI_AREA_NAMES,
    compute_priority_score,
    haversine_meters,
    nearest_karachi_area,
)
from backend.seed import seed_sample_data

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_type TEXT NOT NULL CHECK(incident_type IN ('leak', 'no_water', 'flooding')),
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open', 'in_progress', 'resolved')),
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    area_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    resolved_at TEXT,
    is_sample INTEGER NOT NULL DEFAULT 0,
    admin_note TEXT
);

CREATE INDEX IF NOT EXISTS idx_incidents_type_status ON incidents(incident_type, status);
CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    reporter_id TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'web',
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    note TEXT,
    photo_path TEXT,
    created_at TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_reports_incident_id ON reports(incident_id);
CREATE INDEX IF NOT EXISTS idx_reports_reporter ON reports(incident_id, reporter_id);

CREATE TABLE IF NOT EXISTS resolution_confirmations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    distance_m REAL NOT NULL,
    confirmed_resolved INTEGER NOT NULL CHECK(confirmed_resolved IN (0, 1)),
    note TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(incident_id, user_id)
);

CREATE TABLE IF NOT EXISTS tanker_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    area_name TEXT NOT NULL,
    provider_type TEXT NOT NULL CHECK(provider_type IN ('kwsb_hydrant', 'private')),
    provider_name TEXT,
    capacity_gallons INTEGER NOT NULL,
    price_pkr INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
    reporter_id TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_tanker_area ON tanker_reports(area_name);

CREATE TABLE IF NOT EXISTS admin_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    old_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
);
"""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(ts: str) -> datetime:
    parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def connect_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(settings: Settings) -> None:
    """Create schema if missing and optionally seed Karachi sample data on empty DB."""
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    conn = connect_db(settings.database_path)
    try:
        conn.executescript(SCHEMA_SQL)
        count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        tanker_count = conn.execute("SELECT COUNT(*) FROM tanker_reports").fetchone()[0]
        if settings.seed_sample_data and count == 0 and tanker_count == 0:
            seed_sample_data(conn)
    finally:
        conn.close()


def _photo_url(photo_path: Optional[str]) -> Optional[str]:
    if not photo_path:
        return None
    filename = Path(photo_path).name
    return f"/uploads/{filename}"


def _build_incident_summary(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    now_dt: datetime,
    heavy_rain: bool = False,
    distance_m: Optional[float] = None,
) -> dict[str, Any]:
    incident_id = int(row["id"])
    stats = conn.execute(
        """
        SELECT
            COUNT(DISTINCT reporter_id) AS unique_confirmations,
            COUNT(*) AS total_reports
        FROM reports
        WHERE incident_id = ?
        """,
        (incident_id,),
    ).fetchone()

    latest_note_row = conn.execute(
        """
        SELECT note FROM reports
        WHERE incident_id = ? AND note IS NOT NULL AND TRIM(note) != ''
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (incident_id,),
    ).fetchone()

    latest_photo_row = conn.execute(
        """
        SELECT photo_path FROM reports
        WHERE incident_id = ? AND photo_path IS NOT NULL AND TRIM(photo_path) != ''
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (incident_id,),
    ).fetchone()

    res_counts = conn.execute(
        """
        SELECT
            SUM(CASE WHEN confirmed_resolved = 1 THEN 1 ELSE 0 END) AS yes_count,
            SUM(CASE WHEN confirmed_resolved = 0 THEN 1 ELSE 0 END) AS no_count
        FROM resolution_confirmations
        WHERE incident_id = ?
        """,
        (incident_id,),
    ).fetchone()

    confirmations_count = int(stats["unique_confirmations"] or 0)
    total_reports_count = int(stats["total_reports"] or 0)
    created_dt = _parse_iso(row["created_at"])
    age_hours = round(max(0.0, (now_dt - created_dt).total_seconds() / 3600.0), 1)
    priority_score = compute_priority_score(confirmations_count, age_hours)
    is_flood_high_risk = bool(heavy_rain and row["incident_type"] == "flooding")

    return {
        "id": incident_id,
        "incident_type": row["incident_type"],
        "status": row["status"],
        "lat": float(row["lat"]),
        "lon": float(row["lon"]),
        "area_name": row["area_name"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "resolved_at": row["resolved_at"],
        "is_sample": bool(row["is_sample"]),
        "admin_note": row["admin_note"],
        "confirmations_count": confirmations_count,
        "total_reports_count": total_reports_count,
        "age_hours": age_hours,
        "priority_score": priority_score,
        "resolved_yes_count": int(res_counts["yes_count"] or 0),
        "resolved_no_count": int(res_counts["no_count"] or 0),
        "latest_note": latest_note_row["note"] if latest_note_row else None,
        "latest_photo_url": _photo_url(latest_photo_row["photo_path"]) if latest_photo_row else None,
        "high_risk": is_flood_high_risk,
        "distance_m": round(distance_m, 1) if distance_m is not None else None,
    }


def list_incidents(
    settings: Settings,
    incident_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    include_sample: bool = True,
    heavy_rain: bool = False,
) -> list[dict[str, Any]]:
    now_dt = utc_now()
    clauses: list[str] = []
    params: list[Any] = []

    if incident_type and incident_type != "all":
        clauses.append("incident_type = ?")
        params.append(incident_type)

    if status == "active":
        clauses.append("status IN ('open', 'in_progress')")
    elif status and status != "all":
        clauses.append("status = ?")
        params.append(status)

    if not include_sample:
        clauses.append("is_sample = 0")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    conn = connect_db(settings.database_path)
    try:
        rows = conn.execute(f"SELECT * FROM incidents {where_sql}", params).fetchall()
        items = [_build_incident_summary(conn, row, now_dt, heavy_rain=heavy_rain) for row in rows]
    finally:
        conn.close()

    if search:
        q = search.strip().lower()
        items = [
            item
            for item in items
            if q in item["area_name"].lower()
            or q in (item["latest_note"] or "").lower()
            or q in (item["admin_note"] or "").lower()
            or q in str(item["id"])
        ]

    # Active incidents first, then highest priority score (confirmations + age), then oldest first.
    items.sort(
        key=lambda x: (
            1 if x["status"] in ("open", "in_progress") else 0,
            x["priority_score"],
            x["age_hours"],
        ),
        reverse=True,
    )
    return items


def list_nearby_incidents(
    settings: Settings,
    lat: float,
    lon: float,
    radius_m: float = 1000.0,
    status: Optional[str] = None,
    limit: int = 10,
    heavy_rain: bool = False,
) -> list[dict[str, Any]]:
    now_dt = utc_now()
    clauses: list[str] = []
    params: list[Any] = []
    if status == "active":
        clauses.append("status IN ('open', 'in_progress')")
    elif status and status != "all":
        clauses.append("status = ?")
        params.append(status)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    conn = connect_db(settings.database_path)
    try:
        rows = conn.execute(f"SELECT * FROM incidents {where_sql}", params).fetchall()
        nearby: list[dict[str, Any]] = []
        for row in rows:
            dist = haversine_meters(lat, lon, float(row["lat"]), float(row["lon"]))
            if dist <= radius_m:
                nearby.append(
                    _build_incident_summary(conn, row, now_dt, heavy_rain=heavy_rain, distance_m=dist)
                )
    finally:
        conn.close()

    nearby.sort(key=lambda x: (x["distance_m"] if x["distance_m"] is not None else 1e9))
    return nearby[: max(1, min(limit, 50))]


def get_incident_detail(
    settings: Settings,
    incident_id: int,
    heavy_rain: bool = False,
) -> Optional[dict[str, Any]]:
    now_dt = utc_now()
    conn = connect_db(settings.database_path)
    try:
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not row:
            return None

        summary = _build_incident_summary(conn, row, now_dt, heavy_rain=heavy_rain)
        report_rows = conn.execute(
            """
            SELECT * FROM reports
            WHERE incident_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (incident_id,),
        ).fetchall()
        res_rows = conn.execute(
            """
            SELECT * FROM resolution_confirmations
            WHERE incident_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (incident_id,),
        ).fetchall()
    finally:
        conn.close()

    summary["reports"] = [
        {
            "id": int(r["id"]),
            "incident_id": int(r["incident_id"]),
            "reporter_id": r["reporter_id"],
            "source": r["source"],
            "lat": float(r["lat"]),
            "lon": float(r["lon"]),
            "note": r["note"],
            "photo_url": _photo_url(r["photo_path"]),
            "created_at": r["created_at"],
            "is_sample": bool(r["is_sample"]),
        }
        for r in report_rows
    ]
    summary["resolution_confirmations"] = [
        {
            "id": int(c["id"]),
            "incident_id": int(c["incident_id"]),
            "user_id": c["user_id"],
            "distance_m": round(float(c["distance_m"]), 1),
            "confirmed_resolved": bool(c["confirmed_resolved"]),
            "note": c["note"],
            "created_at": c["created_at"],
        }
        for c in res_rows
    ]
    return summary


def create_report(
    settings: Settings,
    incident_type: str,
    lat: float,
    lon: float,
    reporter_id: str,
    note: Optional[str] = None,
    source: str = "web",
    area_name: Optional[str] = None,
    report_time: Optional[datetime] = None,
) -> dict[str, Any]:
    """Insert a report, grouping same-type reports within radius & window into one incident."""
    now_dt = report_time.astimezone(timezone.utc) if report_time else utc_now()
    now_iso = now_dt.replace(microsecond=0).isoformat()
    cutoff_dt = now_dt - timedelta(hours=settings.cluster_window_hours)

    conn = connect_db(settings.database_path)
    try:
        candidates = conn.execute(
            """
            SELECT * FROM incidents
            WHERE incident_type = ?
              AND status IN ('open', 'in_progress')
            """,
            (incident_type,),
        ).fetchall()

        best_match: Optional[sqlite3.Row] = None
        best_dist = float("inf")
        for row in candidates:
            inc_created = _parse_iso(row["created_at"])
            # Within the last cluster_window_hours relative to report_time
            if inc_created < cutoff_dt or inc_created > now_dt + timedelta(minutes=5):
                continue
            dist = haversine_meters(lat, lon, float(row["lat"]), float(row["lon"]))
            if dist <= settings.cluster_radius_meters and dist < best_dist:
                best_dist = dist
                best_match = row

        grouped = False
        already_counted_for_user = False

        if best_match is not None:
            incident_id = int(best_match["id"])
            grouped = True
            matched_area = best_match["area_name"]
            matched_status = best_match["status"]
            existing_user = conn.execute(
                "SELECT 1 FROM reports WHERE incident_id = ? AND reporter_id = ? LIMIT 1",
                (incident_id, reporter_id),
            ).fetchone()
            already_counted_for_user = existing_user is not None
            conn.execute(
                "UPDATE incidents SET updated_at = ? WHERE id = ?",
                (now_iso, incident_id),
            )
            distance_from_incident = round(best_dist, 1)
        else:
            matched_area = area_name.strip() if (area_name and area_name.strip()) else nearest_karachi_area(lat, lon)
            cur = conn.execute(
                """
                INSERT INTO incidents (
                    incident_type, status, lat, lon, area_name,
                    created_at, updated_at, resolved_at, is_sample, admin_note
                ) VALUES (?, 'open', ?, ?, ?, ?, ?, NULL, 0, NULL)
                """,
                (incident_type, lat, lon, matched_area, now_iso, now_iso),
            )
            incident_id = int(cur.lastrowid)
            matched_status = "open"
            distance_from_incident = 0.0

        rep_cur = conn.execute(
            """
            INSERT INTO reports (
                incident_id, reporter_id, source, lat, lon,
                note, photo_path, created_at, is_sample
            ) VALUES (?, ?, ?, ?, ?, ?, NULL, ?, 0)
            """,
            (incident_id, reporter_id, source, lat, lon, note, now_iso),
        )
        report_id = int(rep_cur.lastrowid)

        counts = conn.execute(
            """
            SELECT COUNT(DISTINCT reporter_id) AS unique_count, COUNT(*) AS total_count
            FROM reports WHERE incident_id = ?
            """,
            (incident_id,),
        ).fetchone()
        conn.commit()
    finally:
        conn.close()

    confirmations_count = int(counts["unique_count"] or 0)
    total_reports_count = int(counts["total_count"] or 0)

    if grouped and already_counted_for_user:
        msg = "Added to existing nearby incident. Your vote was already counted once."
    elif grouped:
        msg = f"Grouped with nearby incident #{incident_id} ({int(distance_from_incident)} m away)."
    else:
        msg = f"New incident #{incident_id} created in {matched_area}."

    return {
        "report_id": report_id,
        "incident_id": incident_id,
        "grouped": grouped,
        "already_counted_for_user": already_counted_for_user,
        "distance_from_incident_m": distance_from_incident,
        "confirmations_count": confirmations_count,
        "total_reports_count": total_reports_count,
        "status": matched_status,
        "area_name": matched_area,
        "photo_upload_url": f"/api/reports/{report_id}/photo",
        "message": msg,
    }


def attach_report_photo(settings: Settings, report_id: int, filename: str) -> Optional[dict[str, Any]]:
    conn = connect_db(settings.database_path)
    try:
        row = conn.execute("SELECT id, incident_id FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE reports SET photo_path = ? WHERE id = ?",
            (filename, report_id),
        )
        conn.execute(
            "UPDATE incidents SET updated_at = ? WHERE id = ?",
            (utc_now().replace(microsecond=0).isoformat(), int(row["incident_id"])),
        )
        conn.commit()
        return {
            "report_id": report_id,
            "incident_id": int(row["incident_id"]),
            "photo_url": _photo_url(filename),
        }
    finally:
        conn.close()


def update_incident_status(
    settings: Settings,
    incident_id: int,
    new_status: str,
    note: Optional[str] = None,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Apply strict Open -> In Progress -> Resolved transition. Returns (incident, error)."""
    conn = connect_db(settings.database_path)
    try:
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not row:
            return None, "not_found"

        current_status = row["status"]
        allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
        if new_status not in allowed:
            return (
                None,
                f"Invalid status transition from '{current_status}' to '{new_status}'. "
                "Allowed flow: open -> in_progress -> resolved.",
            )

        now_iso = utc_now().replace(microsecond=0).isoformat()
        resolved_at = now_iso if new_status == "resolved" else row["resolved_at"]
        cleaned_note = note.strip() if (note and note.strip()) else row["admin_note"]

        conn.execute(
            """
            UPDATE incidents
            SET status = ?, updated_at = ?, resolved_at = ?, admin_note = ?
            WHERE id = ?
            """,
            (new_status, now_iso, resolved_at, cleaned_note, incident_id),
        )
        conn.execute(
            """
            INSERT INTO admin_audit_log (incident_id, old_status, new_status, note, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (incident_id, current_status, new_status, note.strip() if note else None, now_iso),
        )
        conn.commit()
    finally:
        conn.close()

    return get_incident_detail(settings, incident_id), None


def confirm_incident_resolution(
    settings: Settings,
    incident_id: int,
    user_id: str,
    lat: float,
    lon: float,
    confirmed_resolved: bool,
    note: Optional[str] = None,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Record a nearby user's resolution confirmation (unique per user per incident)."""
    conn = connect_db(settings.database_path)
    try:
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not row:
            return None, "not_found"

        distance_m = haversine_meters(lat, lon, float(row["lat"]), float(row["lon"]))
        if distance_m > settings.resolve_confirm_radius_meters:
            return (
                None,
                f"You must be within {int(settings.resolve_confirm_radius_meters)} m of this "
                f"incident to confirm resolution (currently {int(distance_m)} m away).",
            )

        now_iso = utc_now().replace(microsecond=0).isoformat()
        cleaned_note = note.strip() if (note and note.strip()) else None
        conn.execute(
            """
            INSERT INTO resolution_confirmations (
                incident_id, user_id, lat, lon, distance_m,
                confirmed_resolved, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(incident_id, user_id) DO UPDATE SET
                lat = excluded.lat,
                lon = excluded.lon,
                distance_m = excluded.distance_m,
                confirmed_resolved = excluded.confirmed_resolved,
                note = excluded.note,
                created_at = excluded.created_at
            """,
            (
                incident_id,
                user_id,
                lat,
                lon,
                round(distance_m, 1),
                1 if confirmed_resolved else 0,
                cleaned_note,
                now_iso,
            ),
        )
        counts = conn.execute(
            """
            SELECT
                SUM(CASE WHEN confirmed_resolved = 1 THEN 1 ELSE 0 END) AS yes_count,
                SUM(CASE WHEN confirmed_resolved = 0 THEN 1 ELSE 0 END) AS no_count
            FROM resolution_confirmations
            WHERE incident_id = ?
            """,
            (incident_id,),
        ).fetchone()
        conn.commit()
    finally:
        conn.close()

    yes_count = int(counts["yes_count"] or 0)
    no_count = int(counts["no_count"] or 0)
    label = "confirmed resolved" if confirmed_resolved else "reported still unresolved"
    return (
        {
            "incident_id": incident_id,
            "status": row["status"],
            "distance_m": round(distance_m, 1),
            "confirmed_resolved": confirmed_resolved,
            "resolved_yes_count": yes_count,
            "resolved_no_count": no_count,
            "message": f"Recorded: you {label} incident #{incident_id} ({int(distance_m)} m away).",
        },
        None,
    )


def get_high_risk_flood_zones(settings: Settings) -> list[dict[str, Any]]:
    """Return all past and active flooding incident locations for rain-risk highlighting."""
    conn = connect_db(settings.database_path)
    try:
        rows = conn.execute(
            """
            SELECT i.*,
                   COUNT(DISTINCT r.reporter_id) AS confirmations_count,
                   MAX(r.created_at) AS last_reported_at
            FROM incidents i
            LEFT JOIN reports r ON r.incident_id = i.id
            WHERE i.incident_type = 'flooding'
            GROUP BY i.id
            ORDER BY confirmations_count DESC, last_reported_at DESC
            """
        ).fetchall()
    finally:
        conn.close()

    return [
        {
            "incident_id": int(r["id"]),
            "area_name": r["area_name"],
            "lat": float(r["lat"]),
            "lon": float(r["lon"]),
            "status": r["status"],
            "confirmations_count": int(r["confirmations_count"] or 0),
            "last_reported_at": r["last_reported_at"] or r["created_at"],
            "is_sample": bool(r["is_sample"]),
        }
        for r in rows
    ]


def list_tankers(
    settings: Settings,
    area: Optional[str] = None,
    provider_type: Optional[str] = None,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if area and area != "all":
        clauses.append("LOWER(area_name) = LOWER(?)")
        params.append(area.strip())
    if provider_type and provider_type != "all":
        clauses.append("provider_type = ?")
        params.append(provider_type)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    conn = connect_db(settings.database_path)
    try:
        rows = conn.execute(
            f"SELECT * FROM tanker_reports {where_sql} ORDER BY created_at DESC, id DESC",
            params,
        ).fetchall()
        area_rows = conn.execute(
            """
            SELECT DISTINCT area_name FROM tanker_reports ORDER BY area_name ASC
            """
        ).fetchall()
    finally:
        conn.close()

    reports: list[dict[str, Any]] = []
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        cap = int(row["capacity_gallons"])
        price = int(row["price_pkr"])
        per_1000 = round((price / cap) * 1000.0, 0)
        item = {
            "id": int(row["id"]),
            "area_name": row["area_name"],
            "provider_type": row["provider_type"],
            "provider_name": row["provider_name"],
            "capacity_gallons": cap,
            "price_pkr": price,
            "price_per_1000_gal": per_1000,
            "rating": int(row["rating"]),
            "reporter_id": row["reporter_id"],
            "note": row["note"],
            "created_at": row["created_at"],
            "is_sample": bool(row["is_sample"]),
        }
        reports.append(item)
        buckets.setdefault(row["area_name"], []).append(item)

    areas: list[dict[str, Any]] = []
    for area_name, items in buckets.items():
        prices = [x["price_pkr"] for x in items]
        per_1000s = [x["price_per_1000_gal"] for x in items]
        ratings = [x["rating"] for x in items]
        areas.append(
            {
                "area_name": area_name,
                "reports_count": len(items),
                "avg_price_pkr": round(sum(prices) / len(prices), 0),
                "avg_price_per_1000_gal": round(sum(per_1000s) / len(per_1000s), 0),
                "min_price_pkr": min(prices),
                "max_price_pkr": max(prices),
                "min_price_per_1000_gal": min(per_1000s),
                "max_price_per_1000_gal": max(per_1000s),
                "avg_rating": round(sum(ratings) / len(ratings), 1),
                "has_sample_data": any(x["is_sample"] for x in items),
            }
        )
    areas.sort(key=lambda x: (-x["avg_rating"], x["avg_price_per_1000_gal"], x["area_name"]))

    available = sorted(set(KARACHI_AREA_NAMES) | {r["area_name"] for r in area_rows})
    return {
        "areas": areas,
        "reports": reports,
        "available_areas": available,
        "total_reports": len(reports),
    }


def create_tanker_report(
    settings: Settings,
    area_name: str,
    provider_type: str,
    provider_name: Optional[str],
    capacity_gallons: int,
    price_pkr: int,
    rating: int,
    reporter_id: str,
    note: Optional[str],
) -> dict[str, Any]:
    now_iso = utc_now().replace(microsecond=0).isoformat()
    cleaned_area = area_name.strip()
    cleaned_provider = provider_name.strip() if (provider_name and provider_name.strip()) else None
    cleaned_note = note.strip() if (note and note.strip()) else None

    conn = connect_db(settings.database_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO tanker_reports (
                area_name, provider_type, provider_name, capacity_gallons,
                price_pkr, rating, reporter_id, note, created_at, is_sample
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                cleaned_area,
                provider_type,
                cleaned_provider,
                capacity_gallons,
                price_pkr,
                rating,
                reporter_id.strip(),
                cleaned_note,
                now_iso,
            ),
        )
        new_id = int(cur.lastrowid)
        conn.commit()
    finally:
        conn.close()

    return {
        "id": new_id,
        "area_name": cleaned_area,
        "provider_type": provider_type,
        "provider_name": cleaned_provider,
        "capacity_gallons": capacity_gallons,
        "price_pkr": price_pkr,
        "price_per_1000_gal": round((price_pkr / capacity_gallons) * 1000.0, 0),
        "rating": rating,
        "reporter_id": reporter_id.strip(),
        "note": cleaned_note,
        "created_at": now_iso,
        "is_sample": False,
    }


def get_meta_summary(settings: Settings) -> dict[str, Any]:
    conn = connect_db(settings.database_path)
    try:
        inc_total = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        inc_sample = conn.execute("SELECT COUNT(*) FROM incidents WHERE is_sample = 1").fetchone()[0]
        open_count = conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'open'").fetchone()[0]
        prog_count = conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'in_progress'").fetchone()[0]
        res_count = conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'resolved'").fetchone()[0]
        tanker_sample = conn.execute("SELECT COUNT(*) FROM tanker_reports WHERE is_sample = 1").fetchone()[0]
    finally:
        conn.close()

    return {
        "app_name": "Paani Nigraan",
        "city": "Karachi",
        "karachi_center": {"lat": settings.karachi_lat, "lon": settings.karachi_lon},
        "karachi_areas": KARACHI_AREA_NAMES,
        "cluster_radius_meters": settings.cluster_radius_meters,
        "cluster_window_hours": settings.cluster_window_hours,
        "resolve_confirm_radius_meters": settings.resolve_confirm_radius_meters,
        "status_flow": ["open", "in_progress", "resolved"],
        "counts": {
            "total_incidents": int(inc_total),
            "sample_incidents": int(inc_sample),
            "open": int(open_count),
            "in_progress": int(prog_count),
            "resolved": int(res_count),
            "sample_tanker_reports": int(tanker_sample),
        },
        "admin_configured": bool(settings.admin_password),
    }
