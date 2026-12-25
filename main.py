"""FastAPI server for Paani Nigraan."""

from __future__ import annotations

import hmac
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import PROJECT_ROOT, Settings, get_settings
from backend.db import (
    attach_report_photo,
    confirm_incident_resolution,
    create_report,
    create_tanker_report,
    get_high_risk_flood_zones,
    get_incident_detail,
    get_meta_summary,
    init_db,
    list_incidents,
    list_nearby_incidents,
    list_tankers,
    update_incident_status,
)
from backend.models import (
    FloodWarningResponse,
    IncidentDetail,
    IncidentSummary,
    ReportCreateRequest,
    ReportCreateResponse,
    ResolutionConfirmRequest,
    ResolutionConfirmResponse,
    StatusUpdateRequest,
    TankerCreateRequest,
    TankerListResponse,
    TankerReportItem,
)
from backend.weather import get_weather_summary

ALLOWED_IMAGE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

FRONTEND_DIR = PROJECT_ROOT / "frontend"


def verify_admin_password(
    x_admin_password: Optional[str] = Header(default=None, alias="X-Admin-Password"),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.admin_password:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ADMIN_PASSWORD is not configured on the server (.env).",
        )
    if not x_admin_password or not hmac.compare_digest(x_admin_password, settings.admin_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin password / Galat admin password.",
        )


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        settings = get_settings()
        init_db(settings)
        yield

    application = FastAPI(
        title="Paani Nigraan API",
        description="Karachi water leak, shortage, and flooding tracker API.",
        version="1.0.0",
        lifespan=lifespan,
    )

    cfg = get_settings()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    cfg.uploads_dir.mkdir(parents=True, exist_ok=True)
    application.mount("/uploads", StaticFiles(directory=str(cfg.uploads_dir)), name="uploads")

    if FRONTEND_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @application.get("/api/health")
    async def health(settings: Settings = Depends(get_settings)):
        return {
            "status": "ok",
            "app": "Paani Nigraan",
            "database": settings.database_path.name,
        }

    @application.get("/api/meta")
    async def meta(settings: Settings = Depends(get_settings)):
        return get_meta_summary(settings)

    @application.get("/api/flood-warning", response_model=FloodWarningResponse)
    async def flood_warning(
        simulate_heavy_rain: bool = Query(default=False),
        settings: Settings = Depends(get_settings),
    ):
        weather = await get_weather_summary(settings, simulate_heavy_rain=simulate_heavy_rain)
        zones = get_high_risk_flood_zones(settings) if weather["heavy_rain"] else []
        return {**weather, "high_risk_zones": zones}

    @application.get("/api/incidents", response_model=list[IncidentSummary])
    async def api_list_incidents(
        type: Optional[str] = Query(default="all", alias="type"),
        status_filter: Optional[str] = Query(default="all", alias="status"),
        search: Optional[str] = Query(default=None),
        include_sample: bool = Query(default=True),
        simulate_heavy_rain: bool = Query(default=False),
        settings: Settings = Depends(get_settings),
    ):
        valid_types = {"all", "leak", "no_water", "flooding"}
        valid_statuses = {"all", "active", "open", "in_progress", "resolved"}
        if type not in valid_types:
            raise HTTPException(status_code=400, detail=f"Invalid type filter: {type}")
        if status_filter not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"Invalid status filter: {status_filter}")

        weather = await get_weather_summary(settings, simulate_heavy_rain=simulate_heavy_rain)
        return list_incidents(
            settings,
            incident_type=type,
            status=status_filter,
            search=search,
            include_sample=include_sample,
            heavy_rain=bool(weather["heavy_rain"]),
        )

    @application.get("/api/incidents/nearby", response_model=list[IncidentSummary])
    async def api_nearby_incidents(
        lat: float = Query(..., ge=-90.0, le=90.0),
        lon: float = Query(..., ge=-180.0, le=180.0),
        radius_m: float = Query(default=1000.0, gt=0.0, le=20000.0),
        status_filter: Optional[str] = Query(default="all", alias="status"),
        limit: int = Query(default=10, ge=1, le=50),
        simulate_heavy_rain: bool = Query(default=False),
        settings: Settings = Depends(get_settings),
    ):
        weather = await get_weather_summary(settings, simulate_heavy_rain=simulate_heavy_rain)
        return list_nearby_incidents(
            settings,
            lat=lat,
            lon=lon,
            radius_m=radius_m,
            status=status_filter,
            limit=limit,
            heavy_rain=bool(weather["heavy_rain"]),
        )

    @application.get("/api/incidents/{incident_id}", response_model=IncidentDetail)
    async def api_get_incident(
        incident_id: int,
        simulate_heavy_rain: bool = Query(default=False),
        settings: Settings = Depends(get_settings),
    ):
        weather = await get_weather_summary(settings, simulate_heavy_rain=simulate_heavy_rain)
        item = get_incident_detail(settings, incident_id, heavy_rain=bool(weather["heavy_rain"]))
        if not item:
            raise HTTPException(status_code=404, detail="Incident not found.")
        return item

    @application.post("/api/reports", response_model=ReportCreateResponse, status_code=201)
    async def api_create_report(
        payload: ReportCreateRequest,
        settings: Settings = Depends(get_settings),
    ):
        return create_report(
            settings=settings,
            incident_type=payload.incident_type,
            lat=payload.lat,
            lon=payload.lon,
            reporter_id=payload.reporter_id,
            note=payload.note,
            source=payload.source,
            area_name=payload.area_name,
        )

    @application.post("/api/reports/{report_id}/photo")
    async def api_upload_report_photo(
        report_id: int,
        file: UploadFile = File(...),
        settings: Settings = Depends(get_settings),
    ):
        content_type = (file.content_type or "").lower()
        ext = ALLOWED_IMAGE_EXTENSIONS.get(content_type)
        if not ext:
            suffix = Path(file.filename or "").suffix.lower()
            if suffix in {".jpg", ".jpeg", ".png", ".webp"}:
                ext = ".jpg" if suffix == ".jpeg" else suffix
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Only JPG, PNG, or WEBP photos are allowed.",
                )

        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded photo is empty.")
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail="Photo exceeds 5 MB limit.")

        settings.uploads_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{uuid.uuid4().hex}{ext}"
        target = settings.uploads_dir / filename
        target.write_bytes(data)

        result = attach_report_photo(settings, report_id, filename)
        if result is None:
            target.unlink(missing_ok=True)
            raise HTTPException(status_code=404, detail="Report not found.")
        return result

    @application.patch(
        "/api/incidents/{incident_id}/status",
        response_model=IncidentDetail,
        dependencies=[Depends(verify_admin_password)],
    )
    async def api_update_status(
        incident_id: int,
        payload: StatusUpdateRequest,
        settings: Settings = Depends(get_settings),
    ):
        updated, err = update_incident_status(
            settings,
            incident_id=incident_id,
            new_status=payload.status,
            note=payload.note,
        )
        if err == "not_found":
            raise HTTPException(status_code=404, detail="Incident not found.")
        if err:
            raise HTTPException(status_code=400, detail=err)
        return updated

    @application.post(
        "/api/incidents/{incident_id}/confirm-resolution",
        response_model=ResolutionConfirmResponse,
    )
    async def api_confirm_resolution(
        incident_id: int,
        payload: ResolutionConfirmRequest,
        settings: Settings = Depends(get_settings),
    ):
        result, err = confirm_incident_resolution(
            settings=settings,
            incident_id=incident_id,
            user_id=payload.user_id,
            lat=payload.lat,
            lon=payload.lon,
            confirmed_resolved=payload.confirmed_resolved,
            note=payload.note,
        )
        if err == "not_found":
            raise HTTPException(status_code=404, detail="Incident not found.")
        if err:
            raise HTTPException(status_code=400, detail=err)
        return result

    @application.get("/api/tankers", response_model=TankerListResponse)
    async def api_list_tankers(
        area: Optional[str] = Query(default="all"),
        provider_type: Optional[str] = Query(default="all"),
        settings: Settings = Depends(get_settings),
    ):
        if provider_type not in {"all", "kwsb_hydrant", "private"}:
            raise HTTPException(status_code=400, detail=f"Invalid provider_type: {provider_type}")
        return list_tankers(settings, area=area, provider_type=provider_type)

    @application.post("/api/tankers", response_model=TankerReportItem, status_code=201)
    async def api_create_tanker(
        payload: TankerCreateRequest,
        settings: Settings = Depends(get_settings),
    ):
        return create_tanker_report(
            settings=settings,
            area_name=payload.area_name,
            provider_type=payload.provider_type,
            provider_name=payload.provider_name,
            capacity_gallons=payload.capacity_gallons,
            price_pkr=payload.price_pkr,
            rating=payload.rating,
            reporter_id=payload.reporter_id,
            note=payload.note,
        )

    @application.get("/", include_in_schema=False)
    async def serve_dashboard():
        index_file = FRONTEND_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return {"message": "Paani Nigraan API running. Dashboard will be added in Stage 2."}

    @application.get("/tankers", include_in_schema=False)
    async def serve_tankers():
        tankers_file = FRONTEND_DIR / "tankers.html"
        if tankers_file.exists():
            return FileResponse(str(tankers_file))
        return {"message": "Tankers page will be added in Stage 2."}

    return application


app = create_app()
