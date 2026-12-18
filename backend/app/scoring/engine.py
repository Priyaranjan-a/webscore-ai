"""Overall weighted scoring calculator for WebScore AI.

Weights:
- UI/UX Design: 25%
- Performance: 25%
- Mobile Responsiveness: 20%
- SEO: 15%
- Accessibility: 15%

Never invents a score for an unavailable category.
If one or more categories are unavailable, marks overall score as partial and transparently shows
both original weights and re-normalized active weights over the available categories.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

WEIGHTS = {
    "ui_ux": 0.25,
    "performance": 0.25,
    "mobile": 0.20,
    "seo": 0.15,
    "accessibility": 0.15,
}

LABELS = {
    "ui_ux": "UI/UX Design",
    "performance": "Performance",
    "mobile": "Mobile Responsiveness",
    "seo": "SEO",
    "accessibility": "Accessibility",
}


def compute_grade(score: Optional[float]) -> str:
    if score is None:
        return "N/A"
    if score >= 93:
        return "A+"
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    return "D"


def compute_overall_score(
    ui_ux: Dict[str, Any],
    performance: Dict[str, Any],
    mobile: Dict[str, Any],
    seo: Dict[str, Any],
    accessibility: Dict[str, Any],
) -> Dict[str, Any]:
    raw_categories = {
        "ui_ux": (ui_ux.get("score") if ui_ux.get("available") else None, ui_ux.get("reason")),
        "performance": (performance.get("performance_score"), performance.get("notes") if performance.get("performance_score") is None else None),
        "mobile": (mobile.get("score") if mobile.get("available") else None, mobile.get("reason")),
        "seo": (seo.get("score"), None if seo.get("score") is not None else "SEO score could not be calculated."),
        "accessibility": (accessibility.get("score") if accessibility.get("available") else None, accessibility.get("reason")),
    }

    available_weight = sum(WEIGHTS[k] for k, (val, _) in raw_categories.items() if val is not None)
    unavailable_keys = [k for k, (val, _) in raw_categories.items() if val is None]
    is_partial = len(unavailable_keys) > 0

    breakdown: List[Dict[str, Any]] = []
    weighted_sum = 0.0
    for key in ("ui_ux", "performance", "mobile", "seo", "accessibility"):
        score_val, reason = raw_categories[key]
        base_w = WEIGHTS[key]
        if score_val is not None and available_weight > 0:
            eff_w = base_w / available_weight
            contrib = round(float(score_val) * eff_w, 2)
            weighted_sum += float(score_val) * eff_w
            breakdown.append({
                "key": key,
                "label": LABELS[key],
                "score": round(float(score_val), 1),
                "weight": base_w,
                "effective_weight": round(eff_w, 4),
                "contribution": contrib,
                "available": True,
                "reason": None,
            })
        else:
            breakdown.append({
                "key": key,
                "label": LABELS[key],
                "score": None,
                "weight": base_w,
                "effective_weight": 0.0,
                "contribution": 0.0,
                "available": False,
                "reason": reason or "Category could not be analyzed.",
            })

    overall_score = round(weighted_sum, 1) if available_weight > 0 else None
    grade = compute_grade(overall_score)

    # Strengths and weaknesses grounded in real category scores and findings
    strengths: List[str] = []
    weaknesses: List[str] = []

    for item in breakdown:
        if not item["available"]:
            continue
        sc = item["score"]
        if sc >= 85:
            strengths.append(f"Strong {item['label']} score ({sc}/100).")
        elif sc < 65:
            weaknesses.append(f"{item['label']} needs attention ({sc}/100).")

    if seo.get("passed_count", 0) >= 6:
        strengths.append(f"Passed {seo['passed_count']} automated SEO checks.")
    if seo.get("failed_count", 0) > 0:
        weaknesses.append(f"{seo['failed_count']} critical SEO check(s) failed.")

    a11y_sum = accessibility.get("summary") or {}
    if accessibility.get("available"):
        if a11y_sum.get("total_violations", 0) == 0:
            strengths.append("Zero automated axe-core accessibility violations detected.")
        elif a11y_sum.get("critical", 0) > 0 or a11y_sum.get("serious", 0) > 0:
            weaknesses.append(
                f"Detected {a11y_sum.get('critical', 0)} critical and {a11y_sum.get('serious', 0)} serious axe-core violations."
            )

    if mobile.get("available") and not mobile.get("overflow_viewports"):
        strengths.append("No horizontal scroll overflow across tested viewports (320px–1440px).")
    elif mobile.get("overflow_viewports"):
        weaknesses.append(f"Horizontal overflow on {', '.join(mobile['overflow_viewports'][:3])}.")

    return {
        "score": overall_score,
        "grade": grade,
        "is_partial": is_partial,
        "active_weight_pct": round(available_weight * 100),
        "unavailable_categories": [LABELS[k] for k in unavailable_keys],
        "note": (
            f"Partial overall score calculated across {round(available_weight * 100)}% of total weight "
            f"because {', '.join(LABELS[k] for k in unavailable_keys)} could not be scored. "
            "No score was invented for unavailable categories."
            if is_partial
            else "Full weighted score calculated across all 5 categories."
        ),
        "breakdown": breakdown,
        "strengths": strengths[:6],
        "weaknesses": weaknesses[:6],
    }
