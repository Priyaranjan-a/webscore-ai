"""Playwright browser scanner: screenshots, DOM/design extraction, mobile testing, perf timings, axe-core."""

from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Route

from app.config import ASSETS_DIR, SCREENSHOTS_DIR, get_settings
from app.security.ssrf import is_url_safe_for_browser

logger = logging.getLogger(__name__)

VIEWPORTS = [
    {"key": "desktop", "label": "Desktop", "width": 1440, "height": 900, "is_mobile": False},
    {"key": "laptop", "label": "Laptop", "width": 1280, "height": 720, "is_mobile": False},
    {"key": "tablet", "label": "Tablet", "width": 768, "height": 1024, "is_mobile": True},
    {"key": "mobile", "label": "Mobile", "width": 390, "height": 844, "is_mobile": True},
    {"key": "small_mobile", "label": "Small Mobile", "width": 320, "height": 568, "is_mobile": True},
]

AXE_PATH = ASSETS_DIR / "axe.min.js"


def get_browser_info() -> str:
    settings = get_settings()
    if settings.playwright_browser_channel:
        return f"Playwright ({settings.playwright_browser_channel})"
    return "Playwright (Chromium)"


def is_axe_bundled() -> bool:
    return AXE_PATH.exists() and AXE_PATH.stat().st_size > 1000


def is_lighthouse_cli_available() -> bool:
    return shutil.which("lighthouse") is not None


async def _launch_browser(pw) -> Browser:
    settings = get_settings()
    launch_args = [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu-sandbox",
        "--disable-blink-features=AutomationControlled",
    ]
    preferred = (settings.playwright_browser_channel or "").strip()
    candidates = []
    if preferred:
        candidates.append(preferred)
    for fallback in ("chrome", "msedge", ""):
        if fallback not in candidates:
            candidates.append(fallback)

    last_err: Optional[Exception] = None
    for channel in candidates:
        try:
            if channel:
                return await pw.chromium.launch(
                    channel=channel,
                    headless=settings.playwright_headless,
                    args=launch_args,
                )
            return await pw.chromium.launch(
                headless=settings.playwright_headless,
                args=launch_args,
            )
        except Exception as exc:
            last_err = exc
            logger.warning("Could not launch Playwright browser channel '%s': %s", channel or "bundled", exc)
    raise RuntimeError(f"Failed to launch Playwright browser: {last_err}")


async def _safe_route_handler(route: Route) -> None:
    url = route.request.url
    if not is_url_safe_for_browser(url):
        await route.abort("blockedbyclient")
        return
    await route.continue_()


async def _collect_performance_timings(page: Page) -> Dict[str, Any]:
    """Collect real lab timing metrics from the live browser context."""
    return await page.evaluate(
        """() => new Promise((resolve) => {
            const nav = performance.getEntriesByType('navigation')[0] || {};
            const paints = performance.getEntriesByType('paint') || [];
            const fcpEntry = paints.find(p => p.name === 'first-contentful-paint');
            const resources = performance.getEntriesByType('resource') || [];

            let jsBytes = 0, cssBytes = 0, imgBytes = 0, fontBytes = 0, otherBytes = 0;
            let jsCount = 0, cssCount = 0, imgCount = 0, fontCount = 0, otherCount = 0;

            for (const r of resources) {
                const size = r.transferSize || r.encodedBodySize || 0;
                const type = r.initiatorType || '';
                const name = (r.name || '').toLowerCase();
                if (type === 'script' || name.endsWith('.js')) {
                    jsBytes += size; jsCount++;
                } else if (type === 'css' || (type === 'link' && name.includes('.css'))) {
                    cssBytes += size; cssCount++;
                } else if (type === 'img' || /\\.(png|jpe?g|webp|gif|svg|avif)(\\?|$)/.test(name)) {
                    imgBytes += size; imgCount++;
                } else if (name.match(/\\.(woff2?|ttf|otf|eot)(\\?|$)/)) {
                    fontBytes += size; fontCount++;
                } else {
                    otherBytes += size; otherCount++;
                }
            }

            let lcp = window.__webscore_lcp || null;
            let cls = typeof window.__webscore_cls === 'number' ? window.__webscore_cls : null;
            let tbt = typeof window.__webscore_tbt === 'number' ? window.__webscore_tbt : null;

            const totalBytes = jsBytes + cssBytes + imgBytes + fontBytes + otherBytes + (nav.transferSize || 0);
            resolve({
                ttfb_ms: nav.responseStart && nav.requestStart >= 0 ? Math.round(nav.responseStart - nav.requestStart) : null,
                fcp_ms: fcpEntry ? Math.round(fcpEntry.startTime) : null,
                lcp_ms: lcp !== null ? Math.round(lcp) : null,
                cls: cls !== null ? Math.round(cls * 1000) / 1000 : null,
                tbt_ms: tbt !== null ? Math.round(tbt) : null,
                dom_content_loaded_ms: nav.domContentLoadedEventEnd ? Math.round(nav.domContentLoadedEventEnd) : null,
                load_time_ms: nav.loadEventEnd ? Math.round(nav.loadEventEnd) : null,
                resources: {
                    total_requests: resources.length + 1,
                    total_kb: Math.round(totalBytes / 1024),
                    html_kb: Math.round((nav.transferSize || 0) / 1024),
                    js_count: jsCount,
                    js_kb: Math.round(jsBytes / 1024),
                    css_count: cssCount,
                    css_kb: Math.round(cssBytes / 1024),
                    image_count: imgCount,
                    image_kb: Math.round(imgBytes / 1024),
                    font_count: fontCount,
                    font_kb: Math.round(fontBytes / 1024),
                    other_count: otherCount,
                    other_kb: Math.round(otherBytes / 1024),
                },
            });
        })"""
    )


async def _collect_design_signals(page: Page) -> Dict[str, Any]:
    """Extract real visual/DOM design properties from computed styles."""
    return await page.evaluate(
        """() => {
            const getStyle = (el) => window.getComputedStyle(el);
            const bodyStyle = getStyle(document.body);
            const h1 = document.querySelector('h1');
            const h1Style = h1 ? getStyle(h1) : null;

            const rgbToHex = (rgb) => {
                if (!rgb || rgb === 'transparent' || rgb === 'rgba(0, 0, 0, 0)') return null;
                const m = rgb.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
                if (!m) return null;
                return '#' + [m[1], m[2], m[3]].map(x => Number(x).toString(16).padStart(2, '0')).join('').toUpperCase();
            };

            const colorFreq = {};
            const bgFreq = {};
            const fontFreq = {};
            const allEls = Array.from(document.querySelectorAll('h1,h2,h3,p,a,button,span,li,section,header,footer,main,div')).slice(0, 400);

            for (const el of allEls) {
                const st = getStyle(el);
                const c = rgbToHex(st.color);
                if (c) colorFreq[c] = (colorFreq[c] || 0) + 1;
                const bg = rgbToHex(st.backgroundColor);
                if (bg) bgFreq[bg] = (bgFreq[bg] || 0) + 1;
                const f = (st.fontFamily || '').split(',')[0].replace(/['"]/g, '').trim();
                if (f) fontFreq[f] = (fontFreq[f] || 0) + 1;
            }

            const top = (obj, n = 6) => Object.entries(obj)
                .sort((a, b) => b[1] - a[1])
                .slice(0, n)
                .map(([value, count]) => ({ value, count }));

            const buttons = Array.from(document.querySelectorAll('button, a[role="button"], input[type="submit"], a.btn, a[class*="btn"], a[class*="button"]'));
            let smallButtons = 0;
            for (const btn of buttons.slice(0, 60)) {
                const r = btn.getBoundingClientRect();
                if (r.width > 0 && r.height > 0 && (r.height < 32 || r.width < 32)) smallButtons++;
            }

            const imgs = Array.from(document.querySelectorAll('img'));
            let brokenImages = 0;
            let distortedImages = 0;
            for (const img of imgs) {
                const r = img.getBoundingClientRect();
                if (r.width === 0 && r.height === 0) continue;
                if (!img.complete || img.naturalWidth === 0) {
                    brokenImages++;
                } else if (r.width >= 60 && r.height >= 40 && img.naturalHeight > 0) {
                    const natRatio = img.naturalWidth / img.naturalHeight;
                    const renRatio = r.width / r.height;
                    const diff = Math.max(natRatio / renRatio, renRatio / natRatio);
                    if (diff > 1.75) distortedImages++;
                }
            }

            const nav = document.querySelector('header nav, nav');
            const navLinks = nav ? nav.querySelectorAll('a').length : 0;
            const hasHeader = Boolean(document.querySelector('header'));
            const hasFooter = Boolean(document.querySelector('footer'));
            const hasMain = Boolean(document.querySelector('main'));
            const textLen = (document.body.innerText || '').trim().length;

            return {
                background_color: rgbToHex(bodyStyle.backgroundColor) || '#FFFFFF',
                text_color: rgbToHex(bodyStyle.color) || '#000000',
                body_font: (bodyStyle.fontFamily || '').split(',')[0].replace(/['"]/g, '').trim(),
                body_font_size_px: parseFloat(bodyStyle.fontSize) || null,
                h1_font: h1Style ? (h1Style.fontFamily || '').split(',')[0].replace(/['"]/g, '').trim() : null,
                h1_font_size_px: h1Style ? (parseFloat(h1Style.fontSize) || null) : null,
                heading_to_body_ratio: (h1Style && parseFloat(bodyStyle.fontSize) > 0)
                    ? Math.round((parseFloat(h1Style.fontSize) / parseFloat(bodyStyle.fontSize)) * 100) / 100
                    : null,
                dominant_text_colors: top(colorFreq, 6),
                dominant_bg_colors: top(bgFreq, 6),
                font_families: top(fontFreq, 5),
                button_count: buttons.length,
                small_button_count: smallButtons,
                total_images: imgs.length,
                broken_images: brokenImages,
                distorted_images: distortedImages,
                nav_link_count: navLinks,
                has_header: hasHeader,
                has_main: hasMain,
                has_footer: hasFooter,
                word_count: (document.body.innerText || '').trim().split(/\\s+/).filter(Boolean).length,
                text_length: textLen,
            };
        }"""
    )


async def _check_viewport_responsiveness(page: Page, vp: Dict[str, Any]) -> Dict[str, Any]:
    """Run concrete responsiveness measurements at the current viewport size."""
    return await page.evaluate(
        """(vp) => {
            const innerW = window.innerWidth;
            const scrollW = document.documentElement.scrollWidth;
            const hasOverflow = scrollW > innerW + 2;
            const overflowPx = Math.max(0, Math.round(scrollW - innerW));

            // Check overflowing elements
            const overflowingElements = [];
            const candidates = Array.from(document.querySelectorAll('div, section, table, pre, img, nav, header, main, footer, p, h1, h2, h3')).slice(0, 300);
            for (const el of candidates) {
                const r = el.getBoundingClientRect();
                if (r.width > 0 && r.right > innerW + 4) {
                    const tag = el.tagName.toLowerCase();
                    const id = el.id ? '#' + el.id : '';
                    const cls = (typeof el.className === 'string' && el.className.trim())
                        ? '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.')
                        : '';
                    if (overflowingElements.length < 5) {
                        overflowingElements.push(`${tag}${id}${cls} (+${Math.round(r.right - innerW)}px)`);
                    }
                }
            }

            // Text readability (< 12px on visible text nodes)
            const textEls = Array.from(document.querySelectorAll('p, a, li, span, button, label')).slice(0, 250);
            let smallTextCount = 0;
            let visibleTextCount = 0;
            for (const el of textEls) {
                const txt = (el.textContent || '').trim();
                if (txt.length < 2) continue;
                const r = el.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) continue;
                const st = window.getComputedStyle(el);
                if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) continue;
                visibleTextCount++;
                const fs = parseFloat(st.fontSize) || 16;
                if (fs < 12) smallTextCount++;
            }

            // Button / tap target dimensions on touch viewports
            const tapEls = Array.from(document.querySelectorAll('a, button, input[type="submit"], input[type="button"]')).slice(0, 120);
            let smallTapTargets = 0;
            let totalTapTargets = 0;
            for (const el of tapEls) {
                const r = el.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) continue;
                totalTapTargets++;
                if (vp.is_mobile && (r.height < 36 || r.width < 36)) {
                    smallTapTargets++;
                }
            }

            // Image scaling
            const imgs = Array.from(document.querySelectorAll('img'));
            let oversizedImages = 0;
            for (const img of imgs) {
                const r = img.getBoundingClientRect();
                if (r.width > innerW + 4) oversizedImages++;
            }

            // Navigation check
            const nav = document.querySelector('header nav, nav');
            let navOverflows = false;
            if (nav) {
                const nr = nav.getBoundingClientRect();
                if (nav.scrollWidth > nr.width + 6 || nr.right > innerW + 4) {
                    navOverflows = true;
                }
            }

            // Check viewport meta tag
            const vpMeta = document.querySelector('meta[name="viewport"]');
            const hasViewportMeta = Boolean(vpMeta && (vpMeta.getAttribute('content') || '').includes('width=device-width'));

            const issues = [];
            if (hasOverflow) issues.push(`Horizontal overflow of ${overflowPx}px detected.`);
            if (oversizedImages > 0) issues.push(`${oversizedImages} image(s) exceed viewport width.`);
            if (navOverflows) issues.push('Navigation container overflows viewport width.');
            if (vp.is_mobile && smallTapTargets > 3) issues.push(`${smallTapTargets} interactive element(s) smaller than 36px tap target.`);
            if (visibleTextCount > 0 && smallTextCount / visibleTextCount > 0.25) {
                issues.push(`${smallTextCount} visible text element(s) use font size under 12px.`);
            }
            if (vp.is_mobile && !hasViewportMeta) {
                issues.push('Missing responsive viewport meta tag (width=device-width).');
            }

            return {
                key: vp.key,
                label: vp.label,
                width: vp.width,
                height: vp.height,
                is_mobile: vp.is_mobile,
                has_horizontal_overflow: hasOverflow,
                overflow_px: overflowPx,
                overflowing_elements: overflowingElements,
                visible_text_count: visibleTextCount,
                small_text_count: smallTextCount,
                total_tap_targets: totalTapTargets,
                small_tap_targets: smallTapTargets,
                oversized_images: oversizedImages,
                nav_overflows: navOverflows,
                has_viewport_meta: hasViewportMeta,
                issues,
            };
        }""",
        vp,
    )


async def _run_axe_core(page: Page) -> Dict[str, Any]:
    """Inject local axe-core JS and run accessibility audit in live page."""
    if not is_axe_bundled():
        return {
            "available": False,
            "reason": "axe-core script is not bundled on server (expected backend/app/analyzers/assets/axe.min.js).",
            "violations": [],
            "passes_count": 0,
            "incomplete_count": 0,
            "inapplicable_count": 0,
        }
    try:
        axe_script = AXE_PATH.read_text(encoding="utf-8")
        # Execute via CDP evaluate instead of injecting a <script> tag so strict site CSP
        # (e.g., Stripe, GitHub) does not block our local accessibility audit.
        await page.evaluate(axe_script)
        result = await page.evaluate(
            """async () => {
                if (!window.axe) return { error: 'axe failed to initialize' };
                const res = await window.axe.run(document, {
                    resultTypes: ['violations', 'passes', 'incomplete', 'inapplicable']
                });
                return {
                    violations: res.violations.map(v => ({
                        id: v.id,
                        impact: v.impact || 'minor',
                        description: v.description,
                        help: v.help,
                        helpUrl: v.helpUrl,
                        tags: v.tags || [],
                        nodes_count: v.nodes ? v.nodes.length : 0,
                        sample_nodes: (v.nodes || []).slice(0, 3).map(n => ({
                            target: n.target,
                            html: (n.html || '').slice(0, 240),
                            failureSummary: (n.failureSummary || '').slice(0, 300),
                        }))
                    })),
                    passes_count: res.passes ? res.passes.length : 0,
                    incomplete_count: res.incomplete ? res.incomplete.length : 0,
                    inapplicable_count: res.inapplicable ? res.inapplicable.length : 0,
                    axe_version: window.axe.version || 'unknown',
                };
            }"""
        )
        if result.get("error"):
            return {
                "available": False,
                "reason": result["error"],
                "violations": [],
                "passes_count": 0,
                "incomplete_count": 0,
                "inapplicable_count": 0,
            }
        result["available"] = True
        return result
    except Exception as exc:
        logger.exception("axe-core execution failed")
        return {
            "available": False,
            "reason": f"axe-core execution failed: {exc}",
            "violations": [],
            "passes_count": 0,
            "incomplete_count": 0,
            "inapplicable_count": 0,
        }


async def scan_with_playwright(scan_id: str, url: str) -> Dict[str, Any]:
    """Run full isolated Playwright scan and return screenshots, HTML, timings, design, mobile, and axe data."""
    shot_dir: Path = SCREENSHOTS_DIR / scan_id
    shot_dir.mkdir(parents=True, exist_ok=True)

    screenshots: Dict[str, Optional[str]] = {}
    viewport_results: List[Dict[str, Any]] = []
    final_url = url
    http_status: Optional[int] = None
    response_headers: Dict[str, str] = {}
    html = ""
    page_title = ""
    design_signals: Dict[str, Any] = {}
    perf_timings: Dict[str, Any] = {}
    axe_result: Dict[str, Any] = {}
    console_errors: List[str] = []

    async with async_playwright() as pw:
        browser = await _launch_browser(pw)
        try:
            # 1) Desktop isolated context
            context: BrowserContext = await browser.new_context(
                viewport={"width": 1440, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 WebScoreAI/1.0"
                ),
                ignore_https_errors=False,
                java_script_enabled=True,
            )
            try:
                page = await context.new_page()
                page.set_default_timeout(25000)

                # SSRF route blocking inside browser worker
                await page.route("**/*", _safe_route_handler)

                # Inject PerformanceObservers before navigation for real LCP / CLS / TBT
                await page.add_init_script(
                    """
                    window.__webscore_lcp = null;
                    window.__webscore_cls = 0;
                    window.__webscore_tbt = 0;
                    try {
                        new PerformanceObserver((list) => {
                            const entries = list.getEntries();
                            if (entries.length) {
                                const last = entries[entries.length - 1];
                                window.__webscore_lcp = last.renderTime || last.loadTime || last.startTime;
                            }
                        }).observe({ type: 'largest-contentful-paint', buffered: true });
                    } catch (e) {}
                    try {
                        new PerformanceObserver((list) => {
                            for (const entry of list.getEntries()) {
                                if (!entry.hadRecentInput) window.__webscore_cls += entry.value;
                            }
                        }).observe({ type: 'layout-shift', buffered: true });
                    } catch (e) {}
                    try {
                        new PerformanceObserver((list) => {
                            for (const entry of list.getEntries()) {
                                if (entry.duration > 50) window.__webscore_tbt += (entry.duration - 50);
                            }
                        }).observe({ type: 'longtask', buffered: true });
                    } catch (e) {}
                    """
                )

                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text[:200])
                    if msg.type == "error" and len(console_errors) < 10
                    else None,
                )

                try:
                    response = await page.goto(url, wait_until="networkidle", timeout=30000)
                except Exception:
                    # Retry with domcontentloaded for sites with continuous polling/analytics
                    response = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    await asyncio.sleep(2.5)

                if response is not None:
                    http_status = response.status
                    try:
                        response_headers = dict(response.headers)
                    except Exception:
                        response_headers = {}
                final_url = page.url

                # Verify redirect stayed public
                if not is_url_safe_for_browser(final_url):
                    raise RuntimeError("Target redirected to a blocked internal/private address.")

                await asyncio.sleep(1.0)

                page_title = await page.title()
                html = await page.content()

                # Real timing & resource metrics
                perf_timings = await _collect_performance_timings(page)

                # Real computed design signals
                design_signals = await _collect_design_signals(page)

                # Desktop above-the-fold screenshot
                desktop_path = shot_dir / "desktop.png"
                await page.screenshot(path=str(desktop_path), full_page=False, type="png")
                screenshots["desktop"] = f"/screenshots/{scan_id}/desktop.png"

                # Desktop full-page screenshot (capped height via clip if super long)
                try:
                    scroll_h = await page.evaluate("() => Math.min(document.body.scrollHeight || 900, 4200)")
                    desktop_full = shot_dir / "desktop_full.png"
                    await page.screenshot(
                        path=str(desktop_full),
                        clip={"x": 0, "y": 0, "width": 1440, "height": max(900, int(scroll_h))},
                        type="png",
                    )
                    screenshots["desktop_full"] = f"/screenshots/{scan_id}/desktop_full.png"
                except Exception as exc:
                    logger.warning("Full page screenshot skipped: %s", exc)
                    screenshots["desktop_full"] = screenshots.get("desktop")

                # Desktop responsiveness check
                vp_desktop = VIEWPORTS[0]
                viewport_results.append(await _check_viewport_responsiveness(page, vp_desktop))

                # Laptop (1280x720)
                await page.set_viewport_size({"width": 1280, "height": 720})
                await asyncio.sleep(0.4)
                laptop_path = shot_dir / "laptop.png"
                await page.screenshot(path=str(laptop_path), full_page=False, type="png")
                screenshots["laptop"] = f"/screenshots/{scan_id}/laptop.png"
                viewport_results.append(await _check_viewport_responsiveness(page, VIEWPORTS[1]))

                # Restore desktop viewport and run axe-core
                await page.set_viewport_size({"width": 1440, "height": 900})
                await asyncio.sleep(0.3)
                axe_result = await _run_axe_core(page)
            finally:
                await context.close()

            # 2) Mobile / Tablet isolated context (supports is_mobile, touch, viewport meta)
            mobile_ctx: BrowserContext = await browser.new_context(
                viewport={"width": 390, "height": 844},
                is_mobile=True,
                has_touch=True,
                device_scale_factor=2,
                user_agent=(
                    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
                ),
            )
            try:
                mpage = await mobile_ctx.new_page()
                mpage.set_default_timeout(25000)
                await mpage.route("**/*", _safe_route_handler)

                try:
                    await mpage.goto(final_url, wait_until="networkidle", timeout=25000)
                except Exception:
                    await mpage.goto(final_url, wait_until="domcontentloaded", timeout=25000)
                    await asyncio.sleep(2.0)

                await asyncio.sleep(0.6)

                # Mobile 390px
                mob_path = shot_dir / "mobile.png"
                await mpage.screenshot(path=str(mob_path), full_page=False, type="png")
                screenshots["mobile"] = f"/screenshots/{scan_id}/mobile.png"
                viewport_results.append(await _check_viewport_responsiveness(mpage, VIEWPORTS[3]))

                # Tablet 768px
                await mpage.set_viewport_size({"width": 768, "height": 1024})
                await asyncio.sleep(0.4)
                tab_path = shot_dir / "tablet.png"
                await mpage.screenshot(path=str(tab_path), full_page=False, type="png")
                screenshots["tablet"] = f"/screenshots/{scan_id}/tablet.png"
                viewport_results.append(await _check_viewport_responsiveness(mpage, VIEWPORTS[2]))

                # Small Mobile 320px
                await mpage.set_viewport_size({"width": 320, "height": 568})
                await asyncio.sleep(0.4)
                sm_path = shot_dir / "small_mobile.png"
                await mpage.screenshot(path=str(sm_path), full_page=False, type="png")
                screenshots["small_mobile"] = f"/screenshots/{scan_id}/small_mobile.png"
                viewport_results.append(await _check_viewport_responsiveness(mpage, VIEWPORTS[4]))
            finally:
                await mobile_ctx.close()
        finally:
            await browser.close()

    # Order viewports consistently: 1440, 1280, 768, 390, 320
    order = {"desktop": 0, "laptop": 1, "tablet": 2, "mobile": 3, "small_mobile": 4}
    viewport_results.sort(key=lambda v: order.get(v["key"], 99))

    return {
        "final_url": final_url,
        "domain": (urlparse(final_url).hostname or "").lower(),
        "http_status": http_status,
        "response_headers": response_headers,
        "page_title": page_title,
        "html": html,
        "screenshots": screenshots,
        "screenshot_files": {
            k: str(shot_dir / f"{k}.png") for k in ("desktop", "desktop_full", "laptop", "tablet", "mobile", "small_mobile")
            if (shot_dir / f"{k}.png").exists()
        },
        "viewport_results": viewport_results,
        "design_signals": design_signals,
        "perf_timings": perf_timings,
        "axe_result": axe_result,
        "console_errors": console_errors,
    }
