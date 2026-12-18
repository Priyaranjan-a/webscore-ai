"""SQLAlchemy ORM models for WebScore AI."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), default="Guest User")
    hashed_password: Mapped[str] = mapped_column(String(255), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    scans: Mapped[list["WebsiteScan"]] = relationship(back_populates="user")


class WebsiteScan(Base):
    __tablename__ = "website_scans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    url: Mapped[str] = mapped_column(String(2048), index=True, nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(2048), index=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    site_name: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(32), index=True, default="queued")
    current_step: Mapped[str] = mapped_column(String(64), default="validating")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    steps_json: Mapped[list] = mapped_column(JSON, default=list)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=_utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User | None"] = relationship(back_populates="scans")
    result: Mapped["ScanResult | None"] = relationship(
        back_populates="scan", uselist=False, cascade="all, delete-orphan"
    )
    performance_metric: Mapped["PerformanceMetric | None"] = relationship(
        back_populates="scan", uselist=False, cascade="all, delete-orphan"
    )
    seo_findings: Mapped[list["SeoFinding"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    accessibility_findings: Mapped[list["AccessibilityFinding"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    recommendations: Mapped[list["AiRecommendation"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    history_entries: Mapped[list["ScanHistory"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_website_scans_status_created", "status", "created_at"),
    )


class ScanResult(Base):
    __tablename__ = "scan_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("website_scans.id", ondelete="CASCADE"), unique=True, index=True
    )

    # Classification
    category: Mapped[str] = mapped_column(String(64), default="Other")
    purpose: Mapped[str] = mapped_column(Text, default="")
    industry: Mapped[str] = mapped_column(String(120), default="")
    target_audience: Mapped[str] = mapped_column(String(255), default="")
    classification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    classification_source: Mapped[str] = mapped_column(String(64), default="heuristic")

    # Overall & category scores (nullable when unavailable)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    grade: Mapped[str] = mapped_column(String(16), default="N/A")
    score_is_partial: Mapped[bool] = mapped_column(Boolean, default=False)
    score_breakdown_json: Mapped[dict] = mapped_column(JSON, default=dict)

    ui_ux_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ui_ux_available: Mapped[bool] = mapped_column(Boolean, default=False)
    ui_ux_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ui_ux_json: Mapped[dict] = mapped_column(JSON, default=dict)

    performance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    seo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    mobile_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    accessibility_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    strengths_json: Mapped[list] = mapped_column(JSON, default=list)
    weaknesses_json: Mapped[list] = mapped_column(JSON, default=list)

    # Screenshots & responsiveness
    screenshots_json: Mapped[dict] = mapped_column(JSON, default=dict)
    mobile_json: Mapped[dict] = mapped_column(JSON, default=dict)

    # Metadata & raw summary
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    report_pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    scan_duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    scan: Mapped["WebsiteScan"] = relationship(back_populates="result")


class PerformanceMetric(Base):
    __tablename__ = "performance_metrics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("website_scans.id", ondelete="CASCADE"), unique=True, index=True
    )
    source: Mapped[str] = mapped_column(String(120), default="Playwright Chromium")
    field_data_available: Mapped[bool] = mapped_column(Boolean, default=False)
    field_source: Mapped[str | None] = mapped_column(String(120), nullable=True)

    performance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    lcp_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    fcp_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    cls: Mapped[float | None] = mapped_column(Float, nullable=True)
    tbt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttfb_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    inp_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed_index_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    dom_content_loaded_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    load_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)

    field_metrics_json: Mapped[dict] = mapped_column(JSON, default=dict)
    resources_json: Mapped[dict] = mapped_column(JSON, default=dict)
    problems_json: Mapped[list] = mapped_column(JSON, default=list)
    improvements_json: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    scan: Mapped["WebsiteScan"] = relationship(back_populates="performance_metric")


class SeoFinding(Base):
    __tablename__ = "seo_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("website_scans.id", ondelete="CASCADE"), index=True
    )
    check_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(16), index=True, nullable=False)  # passed, warning, failed, info
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    message: Mapped[str] = mapped_column(Text, default="")
    recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict)

    scan: Mapped["WebsiteScan"] = relationship(back_populates="seo_findings")


class AccessibilityFinding(Base):
    __tablename__ = "accessibility_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("website_scans.id", ondelete="CASCADE"), index=True
    )
    rule_id: Mapped[str] = mapped_column(String(100), nullable=False)
    impact: Mapped[str] = mapped_column(String(24), index=True, nullable=False)  # critical, serious, moderate, minor
    description: Mapped[str] = mapped_column(Text, default="")
    help_text: Mapped[str] = mapped_column(Text, default="")
    help_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    nodes_count: Mapped[int] = mapped_column(Integer, default=0)
    sample_nodes_json: Mapped[list] = mapped_column(JSON, default=list)
    wcag_tags_json: Mapped[list] = mapped_column(JSON, default=list)

    scan: Mapped["WebsiteScan"] = relationship(back_populates="accessibility_findings")


class AiRecommendation(Base):
    __tablename__ = "ai_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("website_scans.id", ondelete="CASCADE"), index=True
    )
    priority: Mapped[str] = mapped_column(String(24), index=True, nullable=False)  # Critical, High, Medium, Low
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    what_is_wrong: Mapped[str] = mapped_column(Text, default="")
    why_it_matters: Mapped[str] = mapped_column(Text, default="")
    user_impact: Mapped[str] = mapped_column(Text, default="")
    how_to_fix: Mapped[str] = mapped_column(Text, default="")
    fix_order: Mapped[int] = mapped_column(Integer, default=1)
    code_example: Mapped[str | None] = mapped_column(Text, nullable=True)
    code_language: Mapped[str | None] = mapped_column(String(24), nullable=True)
    source: Mapped[str] = mapped_column(String(64), default="openai")

    scan: Mapped["WebsiteScan"] = relationship(back_populates="recommendations")


class ScanHistory(Base):
    __tablename__ = "scan_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("website_scans.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(2048), index=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    site_name: Mapped[str] = mapped_column(String(255), default="")
    category: Mapped[str] = mapped_column(String(64), default="Other")
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    grade: Mapped[str] = mapped_column(String(16), default="N/A")
    status: Mapped[str] = mapped_column(String(32), default="completed")
    score_is_partial: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=_utcnow)

    scan: Mapped["WebsiteScan"] = relationship(back_populates="history_entries")
