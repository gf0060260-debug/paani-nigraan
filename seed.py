"""Karachi seed data — all records clearly flagged as is_sample=1 ("Sample data")."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def seed_sample_data(conn: sqlite3.Connection) -> None:
    """Populate Karachi sample incidents, reports, resolution confirms, and tanker rates."""
    now = datetime.now(timezone.utc)

    incidents_spec = [
        {
            "type": "leak",
            "status": "open",
            "lat": 24.9182,
            "lon": 67.0974,
            "area_name": "Gulshan-e-Iqbal",
            "hours_ago": 18,
            "admin_note": None,
            "reports": [
                ("seed_u1", 24.9182, 67.0974, "Main pipeline burst near Block 13D signal — sample data", 18),
                ("seed_u2", 24.9185, 67.0978, "Clean water wasting onto main road since morning", 16),
                ("seed_u3", 24.9180, 67.0971, "Same leak reaching service lane", 12),
                ("seed_u4", 24.9184, 67.0972, "Traffic slowed down due to standing leak water", 7),
                ("seed_u5", 24.9181, 67.0976, "Still leaking heavily near bus stop", 3),
            ],
            "resolutions": [],
        },
        {
            "type": "no_water",
            "status": "open",
            "lat": 24.9375,
            "lon": 67.0424,
            "area_name": "North Nazimabad",
            "hours_ago": 22,
            "admin_note": None,
            "reports": [
                ("seed_u6", 24.9375, 67.0424, "No line water in Block H for 3 days — sample data", 22),
                ("seed_u7", 24.9377, 67.0421, "Block H street 4 tanks completely empty", 19),
                ("seed_u8", 24.9372, 67.0428, "Schedule missed again tonight", 11),
                ("seed_u9", 24.9376, 67.0426, "Neighbours sharing tanker cost", 4),
            ],
            "resolutions": [],
        },
        {
            "type": "flooding",
            "status": "open",
            "lat": 24.8358,
            "lon": 67.1315,
            "area_name": "Korangi",
            "hours_ago": 14,
            "admin_note": None,
            "reports": [
                ("seed_u10", 24.8358, 67.1315, "Storm drain backed up near Crossing — sample data", 14),
                ("seed_u11", 24.8361, 67.1319, "Ankle-deep water outside clinic", 10),
                ("seed_u12", 24.8356, 67.1312, "Bikes stalling on flooded patch", 6),
            ],
            "resolutions": [],
        },
        {
            "type": "no_water",
            "status": "in_progress",
            "lat": 24.8721,
            "lon": 67.0597,
            "area_name": "PECHS",
            "hours_ago": 30,
            "admin_note": "Valve team dispatched — sample status",
            "reports": [
                ("seed_u13", 24.8721, 67.0597, "Low pressure / no water in Block 2 — sample data", 30),
                ("seed_u14", 24.8724, 67.0600, "No supply since yesterday morning", 25),
                ("seed_u15", 24.8718, 67.0594, "Same shortage across street 7", 20),
            ],
            "resolutions": [
                ("seed_r1", 24.8722, 67.0598, 0, "Still waiting for pressure", 2),
            ],
        },
        {
            "type": "flooding",
            "status": "in_progress",
            "lat": 24.8594,
            "lon": 67.0249,
            "area_name": "Saddar",
            "hours_ago": 9,
            "admin_note": "Suction pump requested — sample status",
            "reports": [
                ("seed_u16", 24.8594, 67.0249, "Waterlogging near Empress Market lane — sample data", 9),
                ("seed_u17", 24.8597, 67.0251, "Blocked gutter after overflow", 5),
            ],
            "resolutions": [],
        },
        {
            "type": "leak",
            "status": "open",
            "lat": 24.9209,
            "lon": 67.1345,
            "area_name": "Gulistan-e-Johar",
            "hours_ago": 6,
            "admin_note": None,
            "reports": [
                ("seed_u18", 24.9209, 67.1345, "Cracked supply line near Block 15 — sample data", 6),
                ("seed_u19", 24.9212, 67.1348, "Muddy water pooling beside footpath", 2),
            ],
            "resolutions": [],
        },
        {
            "type": "flooding",
            "status": "resolved",
            "lat": 24.8675,
            "lon": 67.0813,
            "area_name": "Shahrah-e-Faisal",
            "hours_ago": 52,
            "admin_note": "Cleared by drainage crew — sample history",
            "reports": [
                ("seed_u20", 24.8675, 67.0813, "Past heavy rain underpass flooding — sample data", 52),
                ("seed_u21", 24.8678, 67.0816, "Lane closed during last downpour", 48),
                ("seed_u22", 24.8673, 67.0810, "Known low-lying choke point", 44),
            ],
            "resolutions": [
                ("seed_r2", 24.8676, 67.0814, 1, "Road is dry now", 26),
                ("seed_r3", 24.8674, 67.0812, 1, "Traffic flowing smoothly", 24),
            ],
        },
        {
            "type": "flooding",
            "status": "resolved",
            "lat": 24.8141,
            "lon": 67.0303,
            "area_name": "Clifton",
            "hours_ago": 74,
            "admin_note": "Drained — sample history",
            "reports": [
                ("seed_u23", 24.8141, 67.0303, "Past waterlogging near Block 5 — sample data", 74),
                ("seed_u24", 24.8143, 67.0305, "Drain cover overflowed last rain", 70),
            ],
            "resolutions": [
                ("seed_r4", 24.8140, 67.0302, 1, "Cleared next morning", 40),
            ],
        },
        {
            "type": "no_water",
            "status": "open",
            "lat": 24.8936,
            "lon": 67.1949,
            "area_name": "Malir",
            "hours_ago": 11,
            "admin_note": None,
            "reports": [
                ("seed_u25", 24.8936, 67.1949, "Morning supply skipped in Model Colony — sample data", 11),
            ],
            "resolutions": [],
        },
        {
            "type": "leak",
            "status": "resolved",
            "lat": 24.8682,
            "lon": 66.9951,
            "area_name": "Lyari",
            "hours_ago": 40,
            "admin_note": "Pipe clamp installed — sample status",
            "reports": [
                ("seed_u26", 24.8682, 66.9951, "Small valve leak repaired — sample data", 40),
                ("seed_u27", 24.8684, 66.9953, "Verified drip stopped", 28),
            ],
            "resolutions": [
                ("seed_r5", 24.8681, 66.9950, 1, "No leak now", 15),
            ],
        },
        {
            "type": "flooding",
            "status": "open",
            "lat": 24.8790,
            "lon": 67.0884,
            "area_name": "Karsaz",
            "hours_ago": 8,
            "admin_note": None,
            "reports": [
                ("seed_u28", 24.8790, 67.0884, "Low-lying patch collects rainwater fast — sample data", 8),
                ("seed_u29", 24.8792, 67.0886, "Drain grating blocked with leaves", 4),
            ],
            "resolutions": [],
        },
    ]

    for spec in incidents_spec:
        created_dt = now - timedelta(hours=spec["hours_ago"])
        latest_report_hours = min(r[4] for r in spec["reports"])
        updated_dt = now - timedelta(hours=latest_report_hours)
        resolved_dt = (now - timedelta(hours=12)) if spec["status"] == "resolved" else None

        cur = conn.execute(
            """
            INSERT INTO incidents (
                incident_type, status, lat, lon, area_name,
                created_at, updated_at, resolved_at, is_sample, admin_note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                spec["type"],
                spec["status"],
                spec["lat"],
                spec["lon"],
                spec["area_name"],
                _iso(created_dt),
                _iso(updated_dt),
                _iso(resolved_dt) if resolved_dt else None,
                spec["admin_note"],
            ),
        )
        incident_id = int(cur.lastrowid)

        for reporter_id, lat, lon, note, r_hours in spec["reports"]:
            conn.execute(
                """
                INSERT INTO reports (
                    incident_id, reporter_id, source, lat, lon,
                    note, photo_path, created_at, is_sample
                ) VALUES (?, ?, 'seed', ?, ?, ?, NULL, ?, 1)
                """,
                (
                    incident_id,
                    reporter_id,
                    lat,
                    lon,
                    note,
                    _iso(now - timedelta(hours=r_hours)),
                ),
            )

        for user_id, lat, lon, confirmed, note, c_hours in spec["resolutions"]:
            conn.execute(
                """
                INSERT INTO resolution_confirmations (
                    incident_id, user_id, lat, lon, distance_m,
                    confirmed_resolved, note, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    incident_id,
                    user_id,
                    lat,
                    lon,
                    35.0,
                    confirmed,
                    note,
                    _iso(now - timedelta(hours=c_hours)),
                ),
            )

    tanker_seed = [
        ("Gulshan-e-Iqbal", "kwsb_hydrant", "NIPA Hydrant (Sample)", 1000, 1800, 4, "seed_t1", "On time, official slip — sample data", 12),
        ("Gulshan-e-Iqbal", "private", "Al-Noor Water Tanker (Sample)", 1000, 3200, 3, "seed_t2", "Arrived in 2 hours — sample data", 28),
        ("Gulshan-e-Iqbal", "private", "Madina Tanker Service (Sample)", 2000, 5600, 4, "seed_t3", "Clean water, fixed rate — sample data", 50),
        ("North Nazimabad", "kwsb_hydrant", "Sakhi Hasan Hydrant (Sample)", 1000, 1750, 3, "seed_t4", "Long queue but official rate — sample data", 15),
        ("North Nazimabad", "private", "Karachi Express Tanker (Sample)", 1000, 3500, 2, "seed_t5", "Late by 3 hours — sample data", 36),
        ("Clifton", "kwsb_hydrant", "Crush Plant Hydrant (Sample)", 1000, 2000, 4, "seed_t6", "Smooth delivery in Block 5 — sample data", 20),
        ("Clifton", "private", "SeaView Sweet Water (Sample)", 1000, 3800, 5, "seed_t7", "Clear water tested with TDS — sample data", 42),
        ("DHA", "private", "Defence Water Supply (Sample)", 1000, 4200, 4, "seed_t8", "Slightly pricey on weekends — sample data", 18),
        ("DHA", "kwsb_hydrant", "Future Colony Hydrant (Sample)", 2000, 3400, 4, "seed_t9", "Booked via helpline — sample data", 60),
        ("Gulistan-e-Johar", "private", "Johar Tankers (Sample)", 1000, 3000, 3, "seed_t10", "Slightly salty water — sample data", 24),
        ("Gulistan-e-Johar", "kwsb_hydrant", "Safoora Hydrant (Sample)", 1000, 1900, 4, "seed_t11", "Good value — sample data", 48),
        ("PECHS", "kwsb_hydrant", "Landhi Hydrant Ref (Sample)", 1000, 2100, 4, "seed_t12", "Driver called ahead — sample data", 30),
        ("PECHS", "private", "Tariq Water Tanker (Sample)", 1000, 3300, 3, "seed_t13", "Fair during peak shortage — sample data", 55),
        ("Korangi", "private", "Korangi Sweet Supply (Sample)", 1000, 2600, 4, "seed_t14", "Affordable local supplier — sample data", 19),
        ("Malir", "kwsb_hydrant", "Malir 15 Hydrant (Sample)", 1000, 1600, 4, "seed_t15", "Fast turnaround — sample data", 26),
        ("Saddar", "private", "City Water Service (Sample)", 1000, 3100, 3, "seed_t16", "Night delivery available — sample data", 33),
    ]

    for area, p_type, p_name, cap, price, rating, rep_id, note, h_ago in tanker_seed:
        conn.execute(
            """
            INSERT INTO tanker_reports (
                area_name, provider_type, provider_name, capacity_gallons,
                price_pkr, rating, reporter_id, note, created_at, is_sample
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                area,
                p_type,
                p_name,
                cap,
                price,
                rating,
                rep_id,
                note,
                _iso(now - timedelta(hours=h_ago)),
            ),
        )

    conn.commit()
