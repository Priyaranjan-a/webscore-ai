"""REST API and WebSocket endpoints for WebScore AI."""

from __future__ import annotations

import asyncio
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.analyzers.playwright_scanner import get_browser_info, is_axe_bundled, is_lighthouse_cli_available
from app.api.scanner_service import (
    _status_payload,
    new_steps,
    register_ws,
    results_cache,
    run_scan_pipeline,
    serialize_full_result,
    unregister_ws,
)
from app.config import REPORTS_DIR, SCREENSHOTS_DIR, get_settings
from app.database.session import SessionLocal, get_db
from app.models.db_models import ScanHistory, WebsiteScan
from app.models.schemas import (
    AnalyzeCreatedResponse,
    AnalyzeRequest,
    EngineStatusResponse,
    HistoryItemSchema,
    ScanStatusResponse,
)
from app.reports.pdf_generator import generate_pdf_report
from app.security.rate_limit import SlidingWindowRateLimiter
from app.security.ssrf import URLValidationError, validate_public_url

router = APIRouter(prefix="/api", tags=["WebScore AI"])

settings = get_settings()
_rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window_seconds,
)


@router.get("/status", response_model=EngineStatusResponse)
def get_engine_status():
    """Return engine configuration status without exposing any secret keys."""
    s = get_settings()
    return EngineStatusResponse(
        openai_configured=s.openai_configured,
        openai_model=s.openai_model,
        openai_vision_model=s.openai_vision_model,
        pagespeed_key_configured=s.pagespeed_key_configured,
        database_type="PostgreSQL" if s.is_postgres else "SQLite (local fallback)",
        playwright_browser=get_browser_info(),
        axe_core_bundled=is_axe_bundled(),
        lighthouse_cli_available=is_lighthouse_cli_available(),
        max_concurrent_scans=s.max_concurrent_scans,
    )


@router.post("/analyze", response_model=AnalyzeCreatedResponse, status_code=202)
async def create_scan(
    payload: AnalyzeRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry_after = _rate_limiter.check(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Please wait {retry_after} seconds before starting another scan.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        normalized_url, hostname, _ = validate_public_url(payload.url)
    except URLValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Optional short-lived cache reuse for identical completed scan
    if not payload.force_refresh and settings.cache_ttl_seconds > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.cache_ttl_seconds)
        recent = (
            db.query(WebsiteScan)
            .filter(
                WebsiteScan.normalized_url == normalized_url,
                WebsiteScan.status == "completed",
                WebsiteScan.completed_at >= cutoff,
            )
            .order_by(desc(WebsiteScan.completed_at))
            .first()
        )
        if recent and recent.result:
            return AnalyzeCreatedResponse(
                scan_id=recent.id,
                url=recent.normalized_url,
                status="completed",
                message="Returned recent cached scan result.",
            )

    scan = WebsiteScan(
        url=payload.url.strip(),
        normalized_url=normalized_url,
        domain=hostname,
        site_name=hostname,
        status="queued",
        current_step="validating",
        progress=0,
        steps_json=new_steps(),
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    # Schedule scan in background event loop
    background_tasks.add_task(run_scan_pipeline, scan.id, normalized_url)

    return AnalyzeCreatedResponse(
        scan_id=scan.id,
        url=normalized_url,
        status="queued",
        message="Website scan queued successfully.",
    )


@router.get("/analyze/{scan_id}", response_model=ScanStatusResponse)
def get_scan_status(scan_id: str, db: Session = Depends(get_db)):
    scan = db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found.")
    return _status_payload(scan)


@router.websocket("/ws/{scan_id}")
async def scan_progress_ws(websocket: WebSocket, scan_id: str):
    await websocket.accept()
    await register_ws(scan_id, websocket)
    try:
        # Send immediate current snapshot
        db = SessionLocal()
        try:
            scan = db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).first()
            if scan:
                await websocket.send_json(_status_payload(scan))
        finally:
            db.close()

        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=20.0)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        unregister_ws(scan_id, websocket)


@router.get("/results/{scan_id}")
def get_scan_results(scan_id: str, db: Session = Depends(get_db)):
    cached = results_cache.get(f"result:{scan_id}")
    if cached:
        return cached

    scan = db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found.")
    if scan.status == "failed":
        raise HTTPException(status_code=422, detail=scan.error_message or "Scan failed.")
    if scan.status != "completed" or not scan.result:
        raise HTTPException(status_code=202, detail="Scan is still in progress.")

    serialized = serialize_full_result(db, scan_id)
    if not serialized:
        raise HTTPException(status_code=404, detail="Scan results not found.")
    results_cache.set(f"result:{scan_id}", serialized)
    return serialized


@router.get("/history", response_model=List[HistoryItemSchema])
def get_scan_history(
    limit: int = Query(50, ge=1, le=200),
    search: str = Query("", max_length=120),
    category: str = Query("", max_length=64),
    db: Session = Depends(get_db),
):
    q = db.query(ScanHistory).order_by(desc(ScanHistory.created_at))
    if search.strip():
        like = f"%{search.strip().lower()}%"
        q = q.filter((ScanHistory.domain.ilike(like)) | (ScanHistory.site_name.ilike(like)) | (ScanHistory.url.ilike(like)))
    if category.strip() and category.strip().lower() != "all":
        q = q.filter(ScanHistory.category == category.strip())
    rows = q.limit(limit).all()
    return [
        HistoryItemSchema(
            scan_id=r.scan_id,
            url=r.url,
            domain=r.domain,
            site_name=r.site_name or r.domain,
            category=r.category,
            overall_score=r.overall_score,
            grade=r.grade,
            score_is_partial=r.score_is_partial,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.delete("/history/{scan_id}")
def delete_scan(scan_id: str, db: Session = Depends(get_db)):
    scan = db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found.")
    db.delete(scan)
    db.commit()
    results_cache.invalidate(f"result:{scan_id}")

    shot_dir = SCREENSHOTS_DIR / scan_id
    if shot_dir.exists():
        shutil.rmtree(shot_dir, ignore_errors=True)
    pdf_file = REPORTS_DIR / f"webscore-report-{scan_id}.pdf"
    if pdf_file.exists():
        pdf_file.unlink(missing_ok=True)
    return {"deleted": True, "scan_id": scan_id}


@router.get("/report/{scan_id}")
def download_pdf_report(scan_id: str, db: Session = Depends(get_db)):
    scan = db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).first()
    if not scan or not scan.result:
        raise HTTPException(status_code=404, detail="Completed scan not found.")

    pdf_path = Path(scan.result.report_pdf_path) if scan.result.report_pdf_path else REPORTS_DIR / f"webscore-report-{scan_id}.pdf"
    if not pdf_path.exists():
        serialized = serialize_full_result(db, scan_id)
        if not serialized:
            raise HTTPException(status_code=404, detail="Scan data not available for PDF export.")
        pdf_path = generate_pdf_report(serialized)
        scan.result.report_pdf_path = str(pdf_path)
        db.commit()

    safe_domain = "".join(c if c.isalnum() or c in "-_." else "_" for c in (scan.domain or "website"))
    filename = f"WebScore-AI-Report-{safe_domain}.pdf"
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=filename,
    )
