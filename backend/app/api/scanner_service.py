"""Background scan orchestrator with real-time step tracking and WebSocket broadcast."""

from __future__ import annotations

import asyncio
import copy
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Set

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.ai.openai_engine import (
    analyze_ui_ux_with_vision,
    classify_website,
    generate_recommendations,
)
from app.analyzers.accessibility_analyzer import analyze_accessibility
from app.analyzers.enhancement_analyzer import analyze_enhancements
from app.analyzers.mobile_analyzer import analyze_mobile_responsiveness
from app.analyzers.performance_analyzer import analyze_performance
from app.analyzers.playwright_scanner import scan_with_playwright
from app.analyzers.seo_analyzer import analyze_seo, extract_page_metadata
from app.config import get_settings
from app.database.session import SessionLocal
from app.models.db_models import (
    AccessibilityFinding,
    AiRecommendation,
    PerformanceMetric,
    ScanHistory,
    ScanResult,
    SeoFinding,
    WebsiteScan,
)
from app.reports.pdf_generator import generate_pdf_report
from app.scoring.engine import compute_overall_score
from app.security.rate_limit import SimpleTTLCache, get_scan_semaphore
from app.security.ssrf import URLValidationError, safe_http_get, validate_public_url

logger = logging.getLogger(__name__)

# Exact 10 scanning steps required by specification
SCAN_STEPS_TEMPLATE = [
    {"key": "validating", "label": "Validating URL", "status": "pending", "detail": None},
    {"key": "connecting", "label": "Connecting to website", "status": "pending", "detail": None},
    {"key": "screenshots", "label": "Capturing screenshots", "status": "pending", "detail": None},
    {"key": "classification", "label": "Detecting website category", "status": "pending", "detail": None},
    {"key": "ui_ux", "label": "Analyzing UI/UX", "status": "pending", "detail": None},
    {"key": "performance", "label": "Testing performance", "status": "pending", "detail": None},
    {"key": "seo", "label": "Checking SEO", "status": "pending", "detail": None},
    {"key": "mobile", "label": "Testing mobile responsiveness", "status": "pending", "detail": None},
    {"key": "accessibility", "label": "Checking accessibility", "status": "pending", "detail": None},
    {"key": "report", "label": "Generating final report", "status": "pending", "detail": None},
]

# In-memory WebSocket subscribers per scan_id and result TTL cache
_ws_clients: Dict[str, Set[WebSocket]] = {}
results_cache = SimpleTTLCache(ttl_seconds=get_settings().cache_ttl_seconds, max_items=128)


def new_steps() -> List[Dict[str, Any]]:
    return copy.deepcopy(SCAN_STEPS_TEMPLATE)


async def register_ws(scan_id: str, ws: WebSocket) -> None:
    _ws_clients.setdefault(scan_id, set()).add(ws)


def unregister_ws(scan_id: str, ws: WebSocket) -> None:
    clients = _ws_clients.get(scan_id)
    if clients:
        clients.discard(ws)
        if not clients:
            _ws_clients.pop(scan_id, None)


async def _broadcast(scan_id: str, payload: Dict[str, Any]) -> None:
    clients = list(_ws_clients.get(scan_id) or [])
    for ws in clients:
        try:
            await ws.send_json(payload)
        except Exception:
            unregister_ws(scan_id, ws)


def _status_payload(scan: WebsiteScan) -> Dict[str, Any]:
    return {
        "scan_id": scan.id,
        "url": scan.normalized_url,
        "domain": scan.domain,
        "site_name": scan.site_name or scan.domain,
        "status": scan.status,
        "current_step": scan.current_step,
        "progress": scan.progress,
        "steps": scan.steps_json or new_steps(),
        "error_message": scan.error_message,
        "created_at": scan.created_at.isoformat() if scan.created_at else None,
        "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
    }


def serialize_full_result(db: Session, scan_id: str) -> Dict[str, Any] | None:
    scan = db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).first()
    if not scan or not scan.result:
        return None
    res: ScanResult = scan.result
    pm: PerformanceMetric | None = scan.performance_metric

    seo_list = [
        {
            "check_key": f.check_key,
            "title": f.title,
            "status": f.status,
            "value": f.value,
            "message": f.message,
            "recommendation": f.recommendation,
            "details": f.details_json or {},
        }
        for f in scan.seo_findings
    ]
    a11y_list = [
        {
            "rule_id": a.rule_id,
            "impact": a.impact,
            "description": a.description,
            "help": a.help_text,
            "help_url": a.help_url,
            "nodes_count": a.nodes_count,
            "sample_nodes": a.sample_nodes_json or [],
            "wcag_tags": a.wcag_tags_json or [],
        }
        for a in scan.accessibility_findings
    ]
    recs_list = [
        {
            "priority": r.priority,
            "category": r.category,
            "title": r.title,
            "what_is_wrong": r.what_is_wrong,
            "why_it_matters": r.why_it_matters,
            "user_impact": r.user_impact,
            "how_to_fix": r.how_to_fix,
            "fix_order": r.fix_order,
            "code_example": r.code_example,
            "code_language": r.code_language,
            "source": r.source,
        }
        for r in sorted(scan.recommendations, key=lambda x: x.fix_order)
    ]

    a11y_meta = (res.metadata_json or {}).get("_a11y_summary") or {}
    seo_meta = (res.metadata_json or {}).get("_seo_summary") or {}
    enhancements_data = (res.metadata_json or {}).get("_enhancements") or {
        "available": False,
        "score": None,
        "total_checks": 0,
        "present_count": 0,
        "partial_count": 0,
        "missing_count": 0,
        "headers_inspected": False,
        "groups": ["Compatibility", "Smoothness", "Security & Trust", "UX & Features"],
        "items": [],
        "top_additions": [],
    }
    recs_source = (res.metadata_json or {}).get("_recs_source") or (recs_list[0]["source"] if recs_list else "none")
    clean_meta = {k: v for k, v in (res.metadata_json or {}).items() if not k.startswith("_")}

    overall_data = {
        "score": res.overall_score,
        "grade": res.grade,
        "is_partial": res.score_is_partial,
        "breakdown": (res.score_breakdown_json or {}).get("breakdown", []),
        "active_weight_pct": (res.score_breakdown_json or {}).get("active_weight_pct", 100),
        "unavailable_categories": (res.score_breakdown_json or {}).get("unavailable_categories", []),
        "note": (res.score_breakdown_json or {}).get("note", ""),
        "strengths": res.strengths_json or [],
        "weaknesses": res.weaknesses_json or [],
    }

    perf_data = {
        "source": pm.source if pm else "Unavailable",
        "field_data_available": pm.field_data_available if pm else False,
        "field_source": pm.field_source if pm else None,
        "performance_score": pm.performance_score if pm else None,
        "lcp_ms": pm.lcp_ms if pm else None,
        "fcp_ms": pm.fcp_ms if pm else None,
        "cls": pm.cls if pm else None,
        "tbt_ms": pm.tbt_ms if pm else None,
        "ttfb_ms": pm.ttfb_ms if pm else None,
        "inp_ms": pm.inp_ms if pm else None,
        "speed_index_ms": pm.speed_index_ms if pm else None,
        "dom_content_loaded_ms": pm.dom_content_loaded_ms if pm else None,
        "load_time_ms": pm.load_time_ms if pm else None,
        "field_metrics": pm.field_metrics_json if pm else {},
        "resources": pm.resources_json if pm else {},
        "problems": pm.problems_json if pm else [],
        "improvements": pm.improvements_json if pm else [],
        "notes": pm.notes if pm else None,
    }

    has_pdf = bool(res.report_pdf_path and Path(res.report_pdf_path).exists())

    return {
        "scan_id": scan.id,
        "url": scan.normalized_url,
        "domain": scan.domain,
        "site_name": scan.site_name or scan.domain,
        "status": scan.status,
        "created_at": scan.created_at,
        "completed_at": scan.completed_at,
        "scan_duration_seconds": res.scan_duration_seconds,
        "classification": {
            "category": res.category,
            "purpose": res.purpose,
            "industry": res.industry,
            "target_audience": res.target_audience,
            "confidence": res.classification_confidence,
            "source": res.classification_source,
            "note": clean_meta.get("classification_note"),
        },
        "overall": overall_data,
        "ui_ux": {
            "available": res.ui_ux_available,
            "score": res.ui_ux_score,
            "reason": res.ui_ux_reason,
            **(res.ui_ux_json or {}),
        },
        "performance": perf_data,
        "seo": {
            "score": res.seo_score,
            "passed_count": seo_meta.get("passed_count", sum(1 for f in seo_list if f["status"] == "passed")),
            "warning_count": seo_meta.get("warning_count", sum(1 for f in seo_list if f["status"] == "warning")),
            "failed_count": seo_meta.get("failed_count", sum(1 for f in seo_list if f["status"] == "failed")),
            "internal_links_count": seo_meta.get("internal_links_count", 0),
            "external_links_count": seo_meta.get("external_links_count", 0),
            "broken_links": seo_meta.get("broken_links", []),
            "findings": seo_list,
        },
        "mobile": {
            "score": res.mobile_score,
            **(res.mobile_json or {}),
        },
        "accessibility": {
            "score": res.accessibility_score,
            "available": a11y_meta.get("available", True),
            "reason": a11y_meta.get("reason"),
            "axe_version": a11y_meta.get("axe_version"),
            "passes_count": a11y_meta.get("passes_count", 0),
            "incomplete_count": a11y_meta.get("incomplete_count", 0),
            "summary": a11y_meta.get("summary", {}),
            "disclaimer": a11y_meta.get(
                "disclaimer",
                "Automated testing cannot guarantee complete WCAG compliance. Manual testing is still required.",
            ),
            "violations": a11y_list,
        },
        "recommendations": recs_list,
        "recommendations_source": recs_source,
        "enhancements": enhancements_data,
        "screenshots": res.screenshots_json or {},
        "metadata": clean_meta,
        "has_pdf": has_pdf,
    }


async def run_scan_pipeline(scan_id: str, target_url: str) -> None:
    settings = get_settings()
    semaphore = get_scan_semaphore(settings.max_concurrent_scans)
    started_monotonic = time.monotonic()

    async def set_step(db: Session, scan: WebsiteScan, step_key: str, status: str, progress: int, detail: str | None = None):
        steps = list(scan.steps_json or new_steps())
        for s in steps:
            if s["key"] == step_key:
                s["status"] = status
                if detail is not None:
                    s["detail"] = detail
                break
        scan.steps_json = steps
        scan.current_step = step_key
        scan.progress = max(scan.progress, min(100, progress))
        db.commit()
        db.refresh(scan)
        await _broadcast(scan_id, _status_payload(scan))

    async with semaphore:
        db = SessionLocal()
        scan = db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).first()
        if not scan:
            db.close()
            return

        try:
            scan.status = "running"
            scan.started_at = datetime.now(timezone.utc)
            scan.steps_json = new_steps()
            db.commit()

            # Step 1: Validating URL
            await set_step(db, scan, "validating", "running", 5, "Checking syntax and SSRF rules...")
            normalized_url, hostname, ips = validate_public_url(target_url)
            scan.normalized_url = normalized_url
            scan.domain = hostname
            await set_step(db, scan, "validating", "completed", 10, f"Verified public host ({ips[0]})")

            # Step 2: Connecting to website
            await set_step(db, scan, "connecting", "running", 15, f"Checking reachability of {hostname}...")
            try:
                preflight = await safe_http_get(normalized_url, timeout=12.0, max_redirects=5)
                http_code = preflight.status_code
                connect_detail = f"Responded with HTTP {http_code}"
                if http_code >= 400 and http_code not in (403, 405, 429):
                    raise URLValidationError(f"Website returned HTTP error status {http_code}.")
            except URLValidationError:
                raise
            except Exception as exc:
                # Some sites block bare HTTP clients with TLS/UA checks; let Playwright attempt full render
                logger.info("Preflight HTTP check note for %s: %s", normalized_url, exc)
                connect_detail = "Proceeding directly with browser render"
            await set_step(db, scan, "connecting", "completed", 22, connect_detail)

            # Step 3: Capturing screenshots + full browser render
            await set_step(db, scan, "screenshots", "running", 30, "Rendering desktop, laptop, tablet, and mobile viewports...")
            pw_data = await asyncio.wait_for(
                scan_with_playwright(scan_id, normalized_url),
                timeout=max(60, settings.scan_timeout_seconds - 20),
            )
            final_url = pw_data["final_url"]
            scan.normalized_url = final_url
            scan.domain = pw_data["domain"] or hostname
            html = pw_data["html"]
            page_title = pw_data["page_title"] or ""
            shot_count = len([v for v in (pw_data.get("screenshots") or {}).values() if v])
            await set_step(db, scan, "screenshots", "completed", 45, f"Captured {shot_count} viewport screenshots")

            # Extract metadata once
            metadata = extract_page_metadata(html, final_url, page_title)
            site_name = (metadata.get("og_tags") or {}).get("og:site_name") or metadata.get("title") or scan.domain
            scan.site_name = site_name[:250]
            db.commit()

            # Step 4: Detecting website category
            await set_step(db, scan, "classification", "running", 52, "Analyzing content, schema, and purpose...")
            classification = await classify_website(final_url, metadata)
            await set_step(
                db,
                scan,
                "classification",
                "completed",
                58,
                f"Detected: {classification['category']} ({int((classification.get('confidence') or 0) * 100)}%)",
            )

            # Step 5: Analyzing UI/UX
            await set_step(db, scan, "ui_ux", "running", 64, "Evaluating visual hierarchy, palette, and typography...")
            ui_ux = await analyze_ui_ux_with_vision(
                final_url,
                pw_data.get("design_signals") or {},
                pw_data.get("screenshot_files") or {},
            )
            await set_step(
                db,
                scan,
                "ui_ux",
                "completed" if ui_ux.get("available") else "warning",
                70,
                f"Score: {ui_ux['score']}/100" if ui_ux.get("available") else "DOM signals captured; AI Vision unavailable (no API key)",
            )

            # Step 6: Testing performance
            await set_step(db, scan, "performance", "running", 74, "Measuring Core Web Vitals and payload size...")
            perf = await analyze_performance(final_url, pw_data.get("perf_timings") or {})
            await set_step(
                db,
                scan,
                "performance",
                "completed",
                80,
                f"{perf['source']} — {perf['performance_score'] if perf['performance_score'] is not None else 'N/A'}/100",
            )

            # Step 7: Checking SEO
            await set_step(db, scan, "seo", "running", 83, "Auditing metadata, schema, robots.txt, sitemap, and links...")
            seo = await analyze_seo(html, final_url, page_title)
            await set_step(
                db,
                scan,
                "seo",
                "completed",
                88,
                f"Score: {seo['score']}/100 ({seo['passed_count']} passed, {seo['failed_count']} failed)",
            )

            # Step 8: Testing mobile responsiveness
            await set_step(db, scan, "mobile", "running", 90, "Checking 1440px, 1280px, 768px, 390px, and 320px viewports...")
            mobile = analyze_mobile_responsiveness(pw_data.get("viewport_results") or [])
            await set_step(
                db,
                scan,
                "mobile",
                "completed",
                93,
                f"Score: {mobile['score']}/100 ({len(mobile.get('overflow_viewports', []))} overflow viewport(s))",
            )

            # Step 9: Checking accessibility
            await set_step(db, scan, "accessibility", "running", 95, "Evaluating axe-core WCAG rules...")
            a11y = analyze_accessibility(pw_data.get("axe_result") or {})
            await set_step(
                db,
                scan,
                "accessibility",
                "completed" if a11y.get("available") else "warning",
                97,
                f"Score: {a11y['score']}/100 ({(a11y.get('summary') or {}).get('total_violations', 0)} violation rule(s))"
                if a11y.get("available")
                else "axe-core unavailable",
            )

            # Step 10: Generating final report, AI recommendations & PDF
            await set_step(db, scan, "report", "running", 98, "Calculating weighted score, recommendations, and PDF...")
            overall = compute_overall_score(ui_ux, perf, mobile, seo, a11y)
            enhancements = analyze_enhancements(
                final_url,
                html,
                pw_data.get("response_headers") or {},
                classification["category"],
            )
            recs, recs_source = await generate_recommendations(
                final_url, classification, ui_ux, perf, seo, mobile, a11y
            )
            duration = round(time.monotonic() - started_monotonic, 2)

            # Persist structured records in database
            stored_meta = {
                "title": metadata.get("title"),
                "meta_description": metadata.get("meta_description"),
                "canonical_url": metadata.get("canonical_url"),
                "lang": metadata.get("lang"),
                "viewport_meta": metadata.get("viewport_meta"),
                "og_tags": metadata.get("og_tags"),
                "schema_types": metadata.get("schema_types"),
                "word_count": metadata.get("word_count"),
                "http_status": pw_data.get("http_status"),
                "console_errors": pw_data.get("console_errors", []),
                "classification_note": classification.get("note"),
                "_seo_summary": {
                    "passed_count": seo.get("passed_count", 0),
                    "warning_count": seo.get("warning_count", 0),
                    "failed_count": seo.get("failed_count", 0),
                    "internal_links_count": seo.get("internal_links_count", 0),
                    "external_links_count": seo.get("external_links_count", 0),
                    "broken_links": seo.get("broken_links", []),
                },
                "_a11y_summary": {
                    "available": a11y.get("available", False),
                    "reason": a11y.get("reason"),
                    "axe_version": a11y.get("axe_version"),
                    "passes_count": a11y.get("passes_count", 0),
                    "incomplete_count": a11y.get("incomplete_count", 0),
                    "summary": a11y.get("summary", {}),
                    "disclaimer": a11y.get("disclaimer", ""),
                },
                "_recs_source": recs_source,
                "_enhancements": enhancements,
            }

            result_row = ScanResult(
                scan_id=scan_id,
                category=classification["category"],
                purpose=classification.get("purpose", ""),
                industry=classification.get("industry", ""),
                target_audience=classification.get("target_audience", ""),
                classification_confidence=classification.get("confidence"),
                classification_source=classification.get("source", "heuristic"),
                overall_score=overall["score"],
                grade=overall["grade"],
                score_is_partial=overall["is_partial"],
                score_breakdown_json={
                    "breakdown": overall["breakdown"],
                    "active_weight_pct": overall["active_weight_pct"],
                    "unavailable_categories": overall["unavailable_categories"],
                    "note": overall["note"],
                },
                ui_ux_score=ui_ux.get("score"),
                ui_ux_available=bool(ui_ux.get("available")),
                ui_ux_reason=ui_ux.get("reason"),
                ui_ux_json={k: v for k, v in ui_ux.items() if k not in ("available", "score", "reason")},
                performance_score=perf.get("performance_score"),
                seo_score=seo.get("score"),
                mobile_score=mobile.get("score"),
                accessibility_score=a11y.get("score"),
                strengths_json=overall["strengths"],
                weaknesses_json=overall["weaknesses"],
                screenshots_json=pw_data.get("screenshots") or {},
                mobile_json={k: v for k, v in mobile.items() if k != "score"},
                metadata_json=stored_meta,
                scan_duration_seconds=duration,
            )
            db.add(result_row)

            db.add(PerformanceMetric(
                scan_id=scan_id,
                source=perf.get("source", "Playwright Chromium"),
                field_data_available=bool(perf.get("field_data_available")),
                field_source=perf.get("field_source"),
                performance_score=perf.get("performance_score"),
                lcp_ms=perf.get("lcp_ms"),
                fcp_ms=perf.get("fcp_ms"),
                cls=perf.get("cls"),
                tbt_ms=perf.get("tbt_ms"),
                ttfb_ms=perf.get("ttfb_ms"),
                inp_ms=perf.get("inp_ms"),
                speed_index_ms=perf.get("speed_index_ms"),
                dom_content_loaded_ms=perf.get("dom_content_loaded_ms"),
                load_time_ms=perf.get("load_time_ms"),
                field_metrics_json=perf.get("field_metrics") or {},
                resources_json=perf.get("resources") or {},
                problems_json=perf.get("problems") or [],
                improvements_json=perf.get("improvements") or [],
                notes=perf.get("notes"),
            ))

            for f in seo.get("findings") or []:
                db.add(SeoFinding(
                    scan_id=scan_id,
                    check_key=f["check_key"],
                    title=f["title"],
                    status=f["status"],
                    value=f.get("value"),
                    message=f.get("message", ""),
                    recommendation=f.get("recommendation"),
                    details_json=f.get("details") or {},
                ))

            for v in a11y.get("violations") or []:
                db.add(AccessibilityFinding(
                    scan_id=scan_id,
                    rule_id=v["rule_id"],
                    impact=v["impact"],
                    description=v.get("description", ""),
                    help_text=v.get("help", ""),
                    help_url=v.get("help_url"),
                    nodes_count=v.get("nodes_count", 0),
                    sample_nodes_json=v.get("sample_nodes") or [],
                    wcag_tags_json=v.get("wcag_tags") or [],
                ))

            for r in recs:
                db.add(AiRecommendation(
                    scan_id=scan_id,
                    priority=r["priority"],
                    category=r["category"],
                    title=r["title"],
                    what_is_wrong=r.get("what_is_wrong", ""),
                    why_it_matters=r.get("why_it_matters", ""),
                    user_impact=r.get("user_impact", ""),
                    how_to_fix=r.get("how_to_fix", ""),
                    fix_order=r.get("fix_order", 1),
                    code_example=r.get("code_example"),
                    code_language=r.get("code_language"),
                    source=r.get("source", "rule_based"),
                ))

            db.add(ScanHistory(
                scan_id=scan_id,
                url=final_url,
                domain=scan.domain,
                site_name=scan.site_name or scan.domain,
                category=classification["category"],
                overall_score=overall["score"],
                grade=overall["grade"],
                score_is_partial=overall["is_partial"],
                status="completed",
            ))

            scan.status = "completed"
            scan.completed_at = datetime.now(timezone.utc)
            db.commit()

            # Generate PDF report
            serialized = serialize_full_result(db, scan_id)
            if serialized:
                try:
                    pdf_path = generate_pdf_report(serialized)
                    result_row.report_pdf_path = str(pdf_path)
                    db.commit()
                    serialized["has_pdf"] = True
                except Exception as exc:
                    logger.warning("PDF report generation failed for %s: %s", scan_id, exc)
                results_cache.set(f"result:{scan_id}", serialized)

            await set_step(db, scan, "report", "completed", 100, f"Report ready in {duration}s")
            logger.info("Scan %s completed for %s in %ss", scan_id, final_url, duration)

        except Exception as exc:
            logger.exception("Scan %s failed for %s", scan_id, target_url)
            msg = str(exc) or type(exc).__name__
            scan.status = "failed"
            scan.error_message = msg[:500]
            scan.completed_at = datetime.now(timezone.utc)
            steps = list(scan.steps_json or new_steps())
            for s in steps:
                if s["key"] == scan.current_step or s["status"] == "running":
                    s["status"] = "failed"
                    s["detail"] = msg[:160]
                    break
            scan.steps_json = steps
            db.commit()
            db.refresh(scan)
            await _broadcast(scan_id, _status_payload(scan))
        finally:
            db.close()
