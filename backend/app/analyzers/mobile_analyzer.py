"""Mobile responsiveness analyzer aggregating Playwright multi-viewport checks."""

from __future__ import annotations

from typing import Any, Dict, List


def analyze_mobile_responsiveness(viewport_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute deterministic mobile responsiveness score (0-100) from 5 real viewports."""
    if not viewport_results:
        return {
            "available": False,
            "score": None,
            "reason": "No viewport measurements were captured.",
            "viewports": [],
            "issues": [],
            "has_viewport_meta": False,
            "overflow_viewports": [],
        }

    score = 100.0
    all_issues: List[str] = []
    overflow_viewports: List[str] = []
    has_vp_meta = any(v.get("has_viewport_meta") for v in viewport_results)

    if not has_vp_meta:
        score -= 22.0
        all_issues.append("Missing <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"> tag.")

    for vp in viewport_results:
        label = f"{vp.get('label', vp.get('key'))} ({vp.get('width')}px)"
        weight = 1.3 if vp.get("is_mobile") else 0.7

        if vp.get("has_horizontal_overflow"):
            px = vp.get("overflow_px", 0)
            penalty = min(16.0, (8.0 + px * 0.05) * weight)
            score -= penalty
            overflow_viewports.append(label)
            all_issues.append(f"{label}: horizontal overflow (+{px}px).")

        if vp.get("oversized_images", 0) > 0:
            score -= min(8.0, vp["oversized_images"] * 2.5 * weight)
            all_issues.append(f"{label}: {vp['oversized_images']} image(s) wider than viewport.")

        if vp.get("nav_overflows"):
            score -= 6.0 * weight
            all_issues.append(f"{label}: navigation bar overflows container width.")

        if vp.get("is_mobile") and vp.get("small_tap_targets", 0) > 3:
            extra = min(10.0, (vp["small_tap_targets"] - 3) * 0.8)
            score -= extra
            all_issues.append(f"{label}: {vp['small_tap_targets']} tap targets smaller than 36px.")

        vis = vp.get("visible_text_count", 0)
        small_t = vp.get("small_text_count", 0)
        if vis > 0 and small_t / vis > 0.25:
            score -= 5.0 * weight
            all_issues.append(f"{label}: {small_t}/{vis} visible text nodes smaller than 12px.")

    final_score = round(max(0.0, min(100.0, score)), 1)

    return {
        "available": True,
        "score": final_score,
        "reason": None,
        "has_viewport_meta": has_vp_meta,
        "overflow_viewports": overflow_viewports,
        "viewports": viewport_results,
        "issues": list(dict.fromkeys(all_issues)),
    }
