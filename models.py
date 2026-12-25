"""Pydantic schemas for Paani Nigraan API."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

IncidentType = Literal["leak", "no_water", "flooding"]
IncidentStatus = Literal["open", "in_progress", "resolved"]
ReportSource = Literal["telegram", "web", "seed"]
ProviderType = Literal["kwsb_hydrant", "private"]


class ReportCreateRequest(BaseModel):
    incident_type: IncidentType
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    reporter_id: str = Field(..., min_length=1, max_length=120)
    note: Optional[str] = Field(default=None, max_length=400)
    source: ReportSource = "web"
    area_name: Optional[str] = Field(default=None, max_length=100)

    @field_validator("reporter_id")
    @classmethod
    def strip_reporter_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reporter_id cannot be blank")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ReportItem(BaseModel):
    id: int
    incident_id: int
    reporter_id: str
    source: str
    lat: float
    lon: float
    note: Optional[str] = None
    photo_url: Optional[str] = None
    created_at: str
    is_sample: bool = False


class ResolutionConfirmationItem(BaseModel):
    id: int
    incident_id: int
    user_id: str
    distance_m: float
    confirmed_resolved: bool
    note: Optional[str] = None
    created_at: str


class ResolutionConfirmRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=120)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    confirmed_resolved: bool = True
    note: Optional[str] = Field(default=None, max_length=300)

    @field_validator("user_id")
    @classmethod
    def strip_user_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("user_id cannot be blank")
        return cleaned


class ResolutionConfirmResponse(BaseModel):
    incident_id: int
    status: IncidentStatus
    distance_m: float
    confirmed_resolved: bool
    resolved_yes_count: int
    resolved_no_count: int
    message: str


class StatusUpdateRequest(BaseModel):
    status: IncidentStatus
    note: Optional[str] = Field(default=None, max_length=300)


class IncidentSummary(BaseModel):
    id: int
    incident_type: IncidentType
    status: IncidentStatus
    lat: float
    lon: float
    area_name: str
    created_at: str
    updated_at: str
    resolved_at: Optional[str] = None
    is_sample: bool
    admin_note: Optional[str] = None
    confirmations_count: int
    total_reports_count: int
    age_hours: float
    priority_score: float
    resolved_yes_count: int
    resolved_no_count: int
    latest_note: Optional[str] = None
    latest_photo_url: Optional[str] = None
    high_risk: bool = False
    distance_m: Optional[float] = None


class IncidentDetail(IncidentSummary):
    reports: list[ReportItem]
    resolution_confirmations: list[ResolutionConfirmationItem]


class ReportCreateResponse(BaseModel):
    report_id: int
    incident_id: int
    grouped: bool
    already_counted_for_user: bool
    distance_from_incident_m: float
    confirmations_count: int
    total_reports_count: int
    status: IncidentStatus
    area_name: str
    photo_upload_url: str
    message: str


class TankerCreateRequest(BaseModel):
    area_name: str = Field(..., min_length=2, max_length=100)
    provider_type: ProviderType = "private"
    provider_name: Optional[str] = Field(default=None, max_length=120)
    capacity_gallons: int = Field(default=1000, ge=500, le=10000)
    price_pkr: int = Field(..., ge=500, le=50000)
    rating: int = Field(..., ge=1, le=5)
    reporter_id: str = Field(default="web-user", min_length=1, max_length=120)
    note: Optional[str] = Field(default=None, max_length=300)

    @field_validator("area_name")
    @classmethod
    def clean_area(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("area_name cannot be blank")
        return cleaned


class TankerReportItem(BaseModel):
    id: int
    area_name: str
    provider_type: ProviderType
    provider_name: Optional[str] = None
    capacity_gallons: int
    price_pkr: int
    price_per_1000_gal: float
    rating: int
    reporter_id: str
    note: Optional[str] = None
    created_at: str
    is_sample: bool


class TankerAreaSummary(BaseModel):
    area_name: str
    reports_count: int
    avg_price_pkr: float
    avg_price_per_1000_gal: float
    min_price_pkr: int
    max_price_pkr: int
    min_price_per_1000_gal: float
    max_price_per_1000_gal: float
    avg_rating: float
    has_sample_data: bool


class TankerListResponse(BaseModel):
    areas: list[TankerAreaSummary]
    reports: list[TankerReportItem]
    available_areas: list[str]
    total_reports: int


class HighRiskZone(BaseModel):
    incident_id: int
    area_name: str
    lat: float
    lon: float
    status: IncidentStatus
    confirmations_count: int
    last_reported_at: str
    is_sample: bool


class FloodWarningResponse(BaseModel):
    city: str = "Karachi"
    lat: float
    lon: float
    is_live: bool
    is_simulated: bool
    source: str
    fetched_at: str
    rain_next_24h_mm: float
    max_hourly_mm: float
    max_probability_pct: int
    threshold_24h_mm: float
    threshold_hourly_mm: float
    heavy_rain: bool
    risk_level: Literal["low", "moderate", "high"]
    headline_en: str
    headline_ru: str
    high_risk_zones: list[HighRiskZone]
