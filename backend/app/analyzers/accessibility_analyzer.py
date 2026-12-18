"""Accessibility analyzer processing real axe-core violations and deterministic scoring."""

from __future__ import annotations

import math
from typing import Any, Dict, List

IMPACT_PENALTY = {
    "critical": 14,
    "serious": 8,
    "moderate": 4,
    "minor": 1.5,
}

IMPACT_ORDER = {"critical": 0, "serious": 1, "moderate": 2, "minor": 3}


def analyze_accessibility(axe_result: Dict[str, Any]) -> Dict[str, Any]:
    """Transform axe-core output into structured severity findings and deterministic score."""
    if not axe_result or not axe_result.get("available"):
        return {
            "available": False,
            "score": None,
            "reason": (axe_result or {}).get("reason") or "axe-core could not be executed on this page.",
            "axe_version": None,
            "passes_count": 0,
            "incomplete_count": 0,
            "summary": {"critical": 0, "serious": 0, "moderate": 0, "minor": 0, "total_violations": 0, "total_nodes": 0},
            "violations": [],
            "disclaimer": (
                "Automated accessibility testing (axe-core) detects common issues but cannot guarantee "
                "complete WCAG 2.1/2.2 compliance. Manual keyboard and screen-reader testing is still required."
            ),
        }

    raw_violations: List[Dict[str, Any]] = axe_result.get("violations") or []
    summary = {"critical": 0, "serious": 0, "moderate": 0, "minor": 0, "total_violations": 0, "total_nodes": 0}
    penalty = 0.0
    findings: List[Dict[str, Any]] = []

    for v in raw_violations:
        impact = (v.get("impact") or "minor").lower()
        if impact not in IMPACT_PENALTY:
            impact = "minor"
        nodes_count = int(v.get("nodes_count") or 0)
        summary[impact] += 1
        summary["total_violations"] += 1
        summary["total_nodes"] += nodes_count

        # Scale penalty mildly with node count so widespread defects weigh more
        multiplier = 1.0 + min(1.0, max(0, nodes_count - 1) * 0.1)
        penalty += IMPACT_PENALTY[impact] * multiplier

        findings.append({
            "rule_id": v.get("id", "unknown"),
            "impact": impact,
            "description": v.get("description", ""),
            "help": v.get("help", ""),
            "help_url": v.get("helpUrl"),
            "nodes_count": nodes_count,
            "sample_nodes": v.get("sample_nodes") or [],
            "wcag_tags": v.get("tags") or [],
        })

    findings.sort(key=lambda x: (IMPACT_ORDER.get(x["impact"], 9), -x["nodes_count"]))

    passes_count = int(axe_result.get("passes_count") or 0)
    # Smooth exponential decay avoids collapsing to 0 on sites with multiple rule violations
    # while strongly penalizing critical/serious defects. 0 violations => 100.0.
    score = 100.0 if penalty <= 0 else round(max(5.0, min(100.0, 100.0 * math.exp(-penalty / 75.0))), 1)

    return {
        "available": True,
        "score": score,
        "reason": None,
        "axe_version": axe_result.get("axe_version", "unknown"),
        "passes_count": passes_count,
        "incomplete_count": int(axe_result.get("incomplete_count") or 0),
        "inapplicable_count": int(axe_result.get("inapplicable_count") or 0),
        "summary": summary,
        "violations": findings,
        "disclaimer": (
            "Automated accessibility testing via axe-core typically catches ~30–50% of accessibility barriers. "
            "It does NOT guarantee complete WCAG compliance; manual keyboard, contrast, and screen-reader testing is required."
        ),
    }
