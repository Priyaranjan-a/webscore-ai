"""Pydantic request/response schemas for WebScore AI API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=3, max_length=2048, description="Public website URL to analyze")
    force_refresh: bool = Field(False, description="Bypass short-lived cache and run a fresh scan")


class ScanStepSchema(BaseModel):
    key: str
    label: str
    status: str  # pending, running, completed, warning, failed
    detail: Optional[str] = None


class AnalyzeCreatedResponse(BaseModel):
    scan_id: str
    url: str
    status: str
    message: str


class ScanStatusResponse(BaseModel):
    scan_id: str
    url: str
    domain: str
    site_name: str
    status: str  # queued, running, completed, failed
    current_step: str
    progress: int
    steps: List[ScanStepSchema]
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class HistoryItemSchema(BaseModel):
    scan_id: str
    url: str
    domain: str
    site_name: str
    category: str
    overall_score: Optional[float] = None
    grade: str
    score_is_partial: bool = False
    status: str
    created_at: datetime


class EngineStatusResponse(BaseModel):
    openai_configured: bool
    openai_model: str
    openai_vision_model: str
    pagespeed_key_configured: bool
    database_type: str
    playwright_browser: str
    axe_core_bundled: bool
    lighthouse_cli_available: bool
    max_concurrent_scans: int


class ScanResultFullResponse(BaseModel):
    scan_id: str
    url: str
    domain: str
    site_name: str
    status: str
    created_at: datetime
    completed_at: Optional[datetime] = None
    scan_duration_seconds: Optional[float] = None

    classification: Dict[str, Any]
    overall: Dict[str, Any]
    ui_ux: Dict[str, Any]
    performance: Dict[str, Any]
    seo: Dict[str, Any]
    mobile: Dict[str, Any]
    accessibility: Dict[str, Any]
    recommendations: List[Dict[str, Any]]
    recommendations_source: str
    enhancements: Dict[str, Any] = Field(default_factory=dict)
    screenshots: Dict[str, Optional[str]]
    metadata: Dict[str, Any]
    has_pdf: bool
