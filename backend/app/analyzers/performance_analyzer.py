"""Performance analyzer integrating PageSpeed Insights API (CrUX field + Lighthouse lab) and Playwright lab timings."""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
from typing import Any, Dict, List, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

PSI_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


def _score_from_thresholds(value: Optional[float], good: float, poor: float) -> Optional[float]:
    if value is None:
        return None
    if value <= good:
        return 100.0
    if value >= poor:
        return 25.0
    ratio = (value - good) / (poor - good)
    return round(100.0 - ratio * 75.0, 1)


def _compute_lab_score(
    lcp_ms: Optional[float],
    fcp_ms: Optional[float],
    cls: Optional[float],
    tbt_ms: Optional[float],
    ttfb_ms: Optional[float],
) -> Optional[float]:
    """Deterministic Core Web Vitals-weighted lab performance score."""
    parts = [
        (_score_from_thresholds(lcp_ms, 2500, 4000), 0.30),
        (_score_from_thresholds(fcp_ms, 1800, 3000), 0.20),
        (_score_from_thresholds(tbt_ms, 200, 600), 0.20),
        (_score_from_thresholds(cls, 0.1, 0.25), 0.15),
        (_score_from_thresholds(ttfb_ms, 800, 1800), 0.15),
    ]
    available = [(s, w) for s, w in parts if s is not None]
    if not available:
        return None
    weight_sum = sum(w for _, w in available)
    return round(sum(s * w for s, w in available) / weight_sum, 1)


async def _try_pagespeed_insights(url: str) -> Optional[Dict[str, Any]]:
    settings = get_settings()
    params = {
        "url": url,
        "category": "performance",
        "strategy": "desktop",
    }
    if settings.pagespeed_key_configured:
        params["key"] = settings.pagespeed_api_key.strip()

    try:
        async with httpx.AsyncClient(timeout=28.0) as client:
            resp = await client.get(PSI_ENDPOINT, params=params)
        if resp.status_code != 200:
            logger.info("PageSpeed Insights returned HTTP %s (falling back to local lab metrics)", resp.status_code)
            return None
        data = resp.json()
        lh = data.get("lighthouseResult", {})
        audits = lh.get("audits", {})
        perf_cat = (lh.get("categories") or {}).get("performance", {})
        raw_score = perf_cat.get("score")

        def audit_num(key: str) -> Optional[float]:
            val = (audits.get(key) or {}).get("numericValue")
            return float(val) if isinstance(val, (int, float)) else None

        # Real-user field data (CrUX) if available
        loading_exp = data.get("loadingExperience", {}) or {}
        metrics_exp = loading_exp.get("metrics") or {}
        field_available = bool(metrics_exp)

        def field_val(key: str) -> Optional[float]:
            m = metrics_exp.get(key)
            if isinstance(m, dict) and isinstance(m.get("percentile"), (int, float)):
                return float(m["percentile"])
            return None

        field_metrics: Dict[str, Any] = {}
        if field_available:
            field_metrics = {
                "overall_category": loading_exp.get("overall_category"),
                "lcp_ms": field_val("LARGEST_CONTENTFUL_PAINT_MS"),
                "inp_ms": field_val("INTERACTION_TO_NEXT_PAINT"),
                "fcp_ms": field_val("FIRST_CONTENTFUL_PAINT_MS"),
                "cls": round(field_val("CUMULATIVE_LAYOUT_SHIFT_SCORE") / 100.0, 3)
                if field_val("CUMULATIVE_LAYOUT_SHIFT_SCORE") is not None
                else None,
                "ttfb_ms": field_val("EXPERIMENTAL_TIME_TO_FIRST_BYTE"),
            }

        problems: List[Dict[str, str]] = []
        improvements: List[str] = []
        for audit_key in (
            "render-blocking-resources",
            "unused-javascript",
            "unused-css-rules",
            "uses-optimized-images",
            "modern-image-formats",
            "uses-responsive-images",
            "unminified-javascript",
            "unminified-css",
            "bootup-time",
            "total-byte-weight",
            "server-response-time",
        ):
            audit = audits.get(audit_key)
            if not isinstance(audit, dict):
                continue
            sc = audit.get("score")
            if isinstance(sc, (int, float)) and sc < 0.9:
                title = audit.get("title", audit_key)
                disp = audit.get("displayValue", "")
                problems.append({"title": title, "detail": disp, "severity": "high" if sc < 0.5 else "medium"})
                improvements.append(f"{title}{f' ({disp})' if disp else ''}")

        return {
            "source": "Google PageSpeed Insights (Lighthouse Lab)",
            "field_data_available": field_available,
            "field_source": "Chrome UX Report (CrUX Real-User Field Data)" if field_available else None,
            "performance_score": round(raw_score * 100, 1) if isinstance(raw_score, (int, float)) else None,
            "lcp_ms": round(audit_num("largest-contentful-paint"), 0) if audit_num("largest-contentful-paint") is not None else None,
            "fcp_ms": round(audit_num("first-contentful-paint"), 0) if audit_num("first-contentful-paint") is not None else None,
            "cls": round(audit_num("cumulative-layout-shift"), 3) if audit_num("cumulative-layout-shift") is not None else None,
            "tbt_ms": round(audit_num("total-blocking-time"), 0) if audit_num("total-blocking-time") is not None else None,
            "ttfb_ms": round(audit_num("server-response-time"), 0) if audit_num("server-response-time") is not None else None,
            "speed_index_ms": round(audit_num("speed-index"), 0) if audit_num("speed-index") is not None else None,
            "inp_ms": field_metrics.get("inp_ms"),
            "field_metrics": field_metrics,
            "problems": problems[:10],
            "improvements": improvements[:10],
        }
    except Exception as exc:
        logger.info("PageSpeed Insights unavailable (%s); using local lab timings.", exc)
        return None


async def _try_local_lighthouse(url: str) -> Optional[Dict[str, Any]]:
    lh_bin = shutil.which("lighthouse")
    if not lh_bin:
        return None
    try:
        proc = await asyncio.create_subprocess_exec(
            lh_bin,
            url,
            "--only-categories=performance",
            "--output=json",
            "--quiet",
            "--chrome-flags=--headless --no-sandbox --disable-dev-shm-usage",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=55)
        if proc.returncode != 0 or not stdout:
            return None
        lh = json.loads(stdout.decode("utf-8", errors="replace"))
        audits = lh.get("audits", {})
        raw_score = (lh.get("categories") or {}).get("performance", {}).get("score")

        def audit_num(key: str) -> Optional[float]:
            val = (audits.get(key) or {}).get("numericValue")
            return float(val) if isinstance(val, (int, float)) else None

        return {
            "source": "Local Google Lighthouse (Lab)",
            "field_data_available": False,
            "field_source": None,
            "performance_score": round(raw_score * 100, 1) if isinstance(raw_score, (int, float)) else None,
            "lcp_ms": round(audit_num("largest-contentful-paint"), 0) if audit_num("largest-contentful-paint") is not None else None,
            "fcp_ms": round(audit_num("first-contentful-paint"), 0) if audit_num("first-contentful-paint") is not None else None,
            "cls": round(audit_num("cumulative-layout-shift"), 3) if audit_num("cumulative-layout-shift") is not None else None,
            "tbt_ms": round(audit_num("total-blocking-time"), 0) if audit_num("total-blocking-time") is not None else None,
            "ttfb_ms": round(audit_num("server-response-time"), 0) if audit_num("server-response-time") is not None else None,
            "speed_index_ms": round(audit_num("speed-index"), 0) if audit_num("speed-index") is not None else None,
            "inp_ms": None,
            "field_metrics": {},
            "problems": [],
            "improvements": [],
        }
    except Exception as exc:
        logger.warning("Local Lighthouse run failed: %s", exc)
        return None


def _derive_resource_problems(timings: Dict[str, Any]) -> tuple[List[Dict[str, str]], List[str]]:
    res = timings.get("resources") or {}
    problems: List[Dict[str, str]] = []
    improvements: List[str] = []

    lcp = timings.get("lcp_ms")
    if lcp is not None and lcp > 2500:
        sev = "high" if lcp > 4000 else "medium"
        problems.append({"title": "Slow Largest Contentful Paint (LCP)", "detail": f"{int(lcp)} ms (target ≤ 2500 ms)", "severity": sev})
        improvements.append("Preload the hero image or critical web font and reduce server response time to lower LCP.")

    cls = timings.get("cls")
    if cls is not None and cls > 0.1:
        sev = "high" if cls > 0.25 else "medium"
        problems.append({"title": "Cumulative Layout Shift (CLS)", "detail": f"{cls} (target ≤ 0.1)", "severity": sev})
        improvements.append("Reserve explicit width/height or aspect-ratio on images, ads, and dynamic embeds.")

    tbt = timings.get("tbt_ms")
    if tbt is not None and tbt > 200:
        sev = "high" if tbt > 600 else "medium"
        problems.append({"title": "High Main-Thread Blocking (TBT)", "detail": f"{int(tbt)} ms (target ≤ 200 ms)", "severity": sev})
        improvements.append("Code-split large JavaScript bundles and defer non-critical third-party scripts.")

    ttfb = timings.get("ttfb_ms")
    if ttfb is not None and ttfb > 800:
        problems.append({"title": "Slow Server Response (TTFB)", "detail": f"{int(ttfb)} ms (target ≤ 800 ms)", "severity": "medium"})
        improvements.append("Enable CDN edge caching, HTTP compression (Brotli/Gzip), and optimize backend queries.")

    img_kb = res.get("image_kb", 0)
    if img_kb > 1200:
        problems.append({"title": "Heavy Image Payload", "detail": f"{img_kb} KB across {res.get('image_count', 0)} images", "severity": "high" if img_kb > 2500 else "medium"})
        improvements.append("Compress images to WebP/AVIF, resize to displayed dimensions, and lazy-load below-the-fold media.")

    js_kb = res.get("js_kb", 0)
    if js_kb > 500:
        problems.append({"title": "Large JavaScript Payload", "detail": f"{js_kb} KB across {res.get('js_count', 0)} scripts", "severity": "high" if js_kb > 1000 else "medium"})
        improvements.append("Tree-shake unused JS, enable minification, and lazy-load non-critical routes/widgets.")

    css_kb = res.get("css_kb", 0)
    if css_kb > 150:
        problems.append({"title": "Large CSS Payload", "detail": f"{css_kb} KB across {res.get('css_count', 0)} stylesheets", "severity": "medium"})
        improvements.append("Purge unused CSS rules and inline only critical above-the-fold styles.")

    total_reqs = res.get("total_requests", 0)
    if total_reqs > 80:
        problems.append({"title": "High Network Request Count", "detail": f"{total_reqs} total requests", "severity": "medium"})
        improvements.append("Combine or remove redundant third-party trackers and apply HTTP/2 multiplexing with caching.")

    return problems, improvements


async def analyze_performance(url: str, playwright_timings: Dict[str, Any]) -> Dict[str, Any]:
    """Run PageSpeed Insights / Lighthouse with real Playwright Chromium lab fallback."""
    psi = await _try_pagespeed_insights(url)
    lh = None if psi else await _try_local_lighthouse(url)

    res = playwright_timings.get("resources") or {}
    pw_problems, pw_improvements = _derive_resource_problems(playwright_timings)

    if psi:
        merged_problems = psi["problems"] + [p for p in pw_problems if p["title"] not in {x["title"] for x in psi["problems"]}]
        merged_improvements = psi["improvements"] + [i for i in pw_improvements if i not in psi["improvements"]]
        return {
            **psi,
            "dom_content_loaded_ms": playwright_timings.get("dom_content_loaded_ms"),
            "load_time_ms": playwright_timings.get("load_time_ms"),
            "resources": res,
            "problems": merged_problems[:12],
            "improvements": merged_improvements[:12],
            "notes": (
                "Lab measurements come from Google Lighthouse via PageSpeed Insights. "
                + (
                    "Real-user field measurements come from CrUX."
                    if psi["field_data_available"]
                    else "Real-user field data (CrUX, including INP) is not available for this URL yet."
                )
            ),
        }

    if lh:
        return {
            **lh,
            "dom_content_loaded_ms": playwright_timings.get("dom_content_loaded_ms"),
            "load_time_ms": playwright_timings.get("load_time_ms"),
            "resources": res,
            "problems": pw_problems,
            "improvements": pw_improvements,
            "notes": (
                "Lab measurements come from local Google Lighthouse CLI. "
                "Real-user field data (CrUX, including INP) requires Google PageSpeed Insights API access."
            ),
        }

    # Genuine Playwright Chromium lab measurements (no fake INP or fake CrUX)
    lab_score = _compute_lab_score(
        playwright_timings.get("lcp_ms"),
        playwright_timings.get("fcp_ms"),
        playwright_timings.get("cls"),
        playwright_timings.get("tbt_ms"),
        playwright_timings.get("ttfb_ms"),
    )
    settings = get_settings()
    reason_note = (
        "Lab measurements were captured directly in Playwright Chromium via Navigation Timing & PerformanceObserver APIs. "
        "Google PageSpeed Insights API did not return data"
        + (" (no PAGESPEED_API_KEY configured — public quota may be rate-limited)." if not settings.pagespeed_key_configured else ".")
        + " Real-user field metrics (including INP) are unavailable without CrUX field data."
    )

    return {
        "source": "Playwright Chromium (Lab Measurement)",
        "field_data_available": False,
        "field_source": None,
        "performance_score": lab_score,
        "lcp_ms": playwright_timings.get("lcp_ms"),
        "fcp_ms": playwright_timings.get("fcp_ms"),
        "cls": playwright_timings.get("cls"),
        "tbt_ms": playwright_timings.get("tbt_ms"),
        "ttfb_ms": playwright_timings.get("ttfb_ms"),
        "speed_index_ms": None,
        "inp_ms": None,
        "dom_content_loaded_ms": playwright_timings.get("dom_content_loaded_ms"),
        "load_time_ms": playwright_timings.get("load_time_ms"),
        "field_metrics": {},
        "resources": res,
        "problems": pw_problems,
        "improvements": pw_improvements,
        "notes": reason_note,
    }
