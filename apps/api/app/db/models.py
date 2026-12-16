from datetime import datetime, timezone
from typing import Any
import uuid

from geoalchemy2 import Geography
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    tier: Mapped[str] = mapped_column(String(40), nullable=False)  # DHH | MEDICAL_COLLEGE | PRIVATE_EMPANELLED
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False).with_variant(Text(), "sqlite"),
        nullable=True,
    )
    mappls_eloc: Mapped[str] = mapped_column(String(24), default="")
    phone: Mapped[str] = mapped_column(String(32), default="+916784250108")
    ct_scan_active: Mapped[bool] = mapped_column(Boolean, default=True)
    blood_bank_active: Mapped[bool] = mapped_column(Boolean, default=True)
    anesthetist_on_duty: Mapped[bool] = mapped_column(Boolean, default=True)
    icu_beds_available: Mapped[int] = mapped_column(Integer, default=4)
    er_load_pct: Mapped[int] = mapped_column(Integer, default=30)
    pm_rahat_empanelled: Mapped[bool] = mapped_column(Boolean, default=True)
    abdm_hfr_id: Mapped[str] = mapped_column(String(64), default="")
    crew_rating_avg: Mapped[float] = mapped_column(Float, default=4.5)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RakshakResponder(Base):
    __tablename__ = "rakshak_responders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    zone: Mapped[str] = mapped_column(String(80), default="NH-16")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False).with_variant(Text(), "sqlite"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=True)
    trained_tier: Mapped[str] = mapped_column(String(32), default="RAKSHAK")  # RAKSHAK | JUNIOR_RAKSHAK


class AmbulanceUnit(Base):
    __tablename__ = "ambulance_units"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    call_sign: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    device_pin: Mapped[str] = mapped_column(String(16), default="1080")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="AVAILABLE")
    active_incident_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"INC-{uuid.uuid4().hex[:8].upper()}")
    case_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)  # PHONE_MEMS|CCTV_IEMS|I3MS_TRUCK|LORA_SOS|SMS_2G|VOICE|WEB_SOS
    device_id: Mapped[str] = mapped_column(String(64), default="UNKNOWN")
    district: Mapped[str] = mapped_column(String(80), default="Bhadrak")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    mappls_eloc: Mapped[str] = mapped_column(String(24), default="")
    g_force: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.9)
    trauma_type: Mapped[str] = mapped_column(String(32), default="HEAD")
    gcs_score: Mapped[int] = mapped_column(Integer, default=7)
    victim_count: Mapped[int] = mapped_column(Integer, default=1)
    state: Mapped[str] = mapped_column(String(40), default="DETECTED")
    locked_hospital_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("hospitals.id"), nullable=True)
    assigned_ambulance_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("ambulance_units.id"), nullable=True)
    assigned_rakshak_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("rakshak_responders.id"), nullable=True)
    voice_transcript: Mapped[str] = mapped_column(Text, default="")
    voice_ai_bypassed: Mapped[bool] = mapped_column(Boolean, default=False)
    route_eta_min: Mapped[float] = mapped_column(Float, default=0.0)
    route_source: Mapped[str] = mapped_column(String(32), default="OSRM")
    route_polyline: Mapped[list[Any]] = mapped_column(JSON, default=list)
    routing_notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    pm_rahat_admitted: Mapped[bool] = mapped_column(Boolean, default=False)
    pm_rahat_amount_inr: Mapped[int] = mapped_column(Integer, default=150000)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class IncidentTimelineEvent(Base):
    __tablename__ = "incident_timeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id"), index=True)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="SYSTEM")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RahVeerReceipt(Base):
    __tablename__ = "rah_veer_receipts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"RV-{uuid.uuid4().hex[:8].upper()}")
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id"), index=True)
    responder_name: Mapped[str] = mapped_column(String(120), nullable=False)
    responder_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    hospital_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reward_amount_inr: Mapped[int] = mapped_column(Integer, default=25000)
    qr_signature: Mapped[str] = mapped_column(String(128), nullable=False)
    qr_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EdarRecord(Base):
    __tablename__ = "edar_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"EDAR-{uuid.uuid4().hex[:8].upper()}")
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id"), unique=True)
    police_station: Mapped[str] = mapped_column(String(120), default="Bhadrak Town PS")
    district: Mapped[str] = mapped_column(String(80), default="Bhadrak")
    draft_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    sla_stage: Mapped[str] = mapped_column(String(24), default="IIC_0H")  # IIC_0H | SDPO_12H | SP_18H | VERIFIED
    sla_elapsed_hours: Mapped[float] = mapped_column(Float, default=0.0)
    sla_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    tms_payout_status: Mapped[str] = mapped_column(String(32), default="PENDING")  # PENDING | LOCKED_10_DAY | PAID
    offline_pdf_hash: Mapped[str] = mapped_column(String(128), default="")


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"OUT-{uuid.uuid4().hex[:8].upper()}")
    aggregate_id: Mapped[str] = mapped_column(String(64), index=True)
    target: Mapped[str] = mapped_column(String(40), default="EDAR_TMS")
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")  # PENDING | RETRYING | SYNCED | DLQ
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(Text, default="")
    next_retry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MutationReceipt(Base):
    __tablename__ = "mutation_receipts"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GovernanceSetting(Base):
    __tablename__ = "governance_settings"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
