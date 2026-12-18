"""Professional PDF report generator using ReportLab."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.config import REPORTS_DIR, SCREENSHOTS_DIR

NAVY = colors.HexColor("#0B1120")
INDIGO = colors.HexColor("#4F46E5")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
LIGHT_BG = colors.HexColor("#F1F5F9")
GREEN = colors.HexColor("#059669")
AMBER = colors.HexColor("#D97706")
RED = colors.HexColor("#DC2626")


def _esc(text: Any) -> str:
    s = str(text or "")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _score_color(score: float | None):
    if score is None:
        return MUTED
    if score >= 85:
        return GREEN
    if score >= 65:
        return AMBER
    return RED


def generate_pdf_report(result_payload: Dict[str, Any]) -> Path:
    scan_id = result_payload["scan_id"]
    out_path = REPORTS_DIR / f"webscore-report-{scan_id}.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title=f"WebScore AI Report - {result_payload.get('domain', '')}",
        author="WebScore AI",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("WSTitle", parent=styles["Heading1"], fontSize=22, textColor=colors.white, spaceAfter=4)
    sub_style = ParagraphStyle("WSSub", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#CBD5E1"))
    h2_style = ParagraphStyle("WSH2", parent=styles["Heading2"], fontSize=13, textColor=NAVY, spaceBefore=14, spaceAfter=6)
    body_style = ParagraphStyle("WSBody", parent=styles["Normal"], fontSize=9, textColor=SLATE, leading=13)
    small_style = ParagraphStyle("WSSmall", parent=styles["Normal"], fontSize=8, textColor=MUTED, leading=11)

    story: List[Any] = []

    # Header banner
    overall = result_payload.get("overall") or {}
    classification = result_payload.get("classification") or {}
    overall_score = overall.get("score")
    grade = overall.get("grade", "N/A")
    score_label = f"{overall_score}/100 ({grade})" if overall_score is not None else "N/A"
    completed_at = result_payload.get("completed_at") or datetime.utcnow().isoformat()
    if hasattr(completed_at, "strftime"):
        date_str = completed_at.strftime("%Y-%m-%d %H:%M UTC")
    else:
        date_str = str(completed_at)[:19].replace("T", " ")

    banner_data = [
        [
            Paragraph(f"WebScore AI Report", title_style),
            Paragraph(
                f"<font size='20' color='#FFFFFF'><b>{_esc(score_label)}</b></font><br/>"
                f"<font size='8' color='#CBD5E1'>{'Partial Score' if overall.get('is_partial') else 'Overall Score'}</font>",
                ParagraphStyle("RightScore", alignment=2, textColor=colors.white),
            ),
        ],
        [
            Paragraph(
                f"{_esc(result_payload.get('site_name') or result_payload.get('domain'))} &bull; "
                f"{_esc(result_payload.get('url'))}<br/>"
                f"Category: {_esc(classification.get('category', 'Other'))} &bull; Scanned: {_esc(date_str)}",
                sub_style,
            ),
            Paragraph("Analyze. Score. Improve.", ParagraphStyle("Tag", alignment=2, fontSize=8.5, textColor=colors.HexColor("#A5B4FC"))),
        ],
    ]
    banner = Table(banner_data, colWidths=[12.5 * cm, 5.3 * cm])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 14),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("ROUNDEDCORNERS", [8, 8, 8, 8]),
    ]))
    story.append(banner)
    story.append(Spacer(1, 10))

    # Website classification summary
    story.append(Paragraph("Website Classification", h2_style))
    story.append(
        Paragraph(
            f"<b>Category:</b> {_esc(classification.get('category'))} &nbsp;&nbsp; "
            f"<b>Industry:</b> {_esc(classification.get('industry'))} &nbsp;&nbsp; "
            f"<b>Confidence:</b> {int((classification.get('confidence') or 0) * 100)}% "
            f"({_esc(classification.get('source'))})<br/>"
            f"<b>Purpose:</b> {_esc(classification.get('purpose'))}<br/>"
            f"<b>Target Audience:</b> {_esc(classification.get('target_audience'))}",
            body_style,
        )
    )

    # Category Score Breakdown Table
    story.append(Paragraph("Score Breakdown", h2_style))
    rows = [["Category", "Score", "Base Weight", "Status / Notes"]]
    for b in overall.get("breakdown") or []:
        sc = f"{b['score']}/100" if b.get("available") and b.get("score") is not None else "Unavailable"
        wt = f"{int(round(b['weight'] * 100))}%"
        note = "Scored" if b.get("available") else (b.get("reason") or "Unavailable")
        rows.append([_esc(b["label"]), sc, wt, _esc(note[:90])])

    score_tbl = Table(rows, colWidths=[4.5 * cm, 2.8 * cm, 2.5 * cm, 8.0 * cm])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    for i, b in enumerate(overall.get("breakdown") or [], start=1):
        style_cmds.append(("TEXTCOLOR", (1, i), (1, i), _score_color(b.get("score"))))
        style_cmds.append(("FONTNAME", (1, i), (1, i), "Helvetica-Bold"))
    score_tbl.setStyle(TableStyle(style_cmds))
    story.append(score_tbl)

    if overall.get("note"):
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<i>Note: {_esc(overall['note'])}</i>", small_style))

    # Screenshots side by side (desktop + mobile)
    desktop_img_path = SCREENSHOTS_DIR / scan_id / "desktop.png"
    mobile_img_path = SCREENSHOTS_DIR / scan_id / "mobile.png"
    if desktop_img_path.exists() or mobile_img_path.exists():
        story.append(Paragraph("Captured Screenshots", h2_style))
        cells = []
        widths = []
        if desktop_img_path.exists():
            cells.append(RLImage(str(desktop_img_path), width=11.5 * cm, height=7.2 * cm, kind="proportional"))
            widths.append(12.2 * cm)
        if mobile_img_path.exists():
            cells.append(RLImage(str(mobile_img_path), width=3.4 * cm, height=7.2 * cm, kind="proportional"))
            widths.append(5.6 * cm)
        img_tbl = Table([cells], colWidths=widths)
        img_tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(img_tbl)

    # Performance Metrics
    perf = result_payload.get("performance") or {}
    story.append(Paragraph("Performance &amp; Core Web Vitals", h2_style))
    story.append(Paragraph(f"<b>Data Source:</b> {_esc(perf.get('source'))}", body_style))
    cwv_rows = [
        ["Metric", "Lab Value", "Field Data (CrUX)"],
        ["LCP (Largest Contentful Paint)", f"{int(perf['lcp_ms'])} ms" if perf.get("lcp_ms") is not None else "N/A", f"{int(perf['field_metrics']['lcp_ms'])} ms" if (perf.get("field_metrics") or {}).get("lcp_ms") is not None else "Unavailable"],
        ["FCP (First Contentful Paint)", f"{int(perf['fcp_ms'])} ms" if perf.get("fcp_ms") is not None else "N/A", f"{int(perf['field_metrics']['fcp_ms'])} ms" if (perf.get("field_metrics") or {}).get("fcp_ms") is not None else "Unavailable"],
        ["CLS (Cumulative Layout Shift)", str(perf["cls"]) if perf.get("cls") is not None else "N/A", str((perf.get("field_metrics") or {}).get("cls")) if (perf.get("field_metrics") or {}).get("cls") is not None else "Unavailable"],
        ["TBT (Total Blocking Time)", f"{int(perf['tbt_ms'])} ms" if perf.get("tbt_ms") is not None else "N/A", "Lab-only metric"],
        ["INP (Interaction to Next Paint)", "Requires field data", f"{int(perf['inp_ms'])} ms" if perf.get("inp_ms") is not None else "Unavailable"],
        ["TTFB (Time to First Byte)", f"{int(perf['ttfb_ms'])} ms" if perf.get("ttfb_ms") is not None else "N/A", f"{int(perf['field_metrics']['ttfb_ms'])} ms" if (perf.get("field_metrics") or {}).get("ttfb_ms") is not None else "Unavailable"],
    ]
    cwv_tbl = Table(cwv_rows, colWidths=[6.8 * cm, 5.5 * cm, 5.5 * cm])
    cwv_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(cwv_tbl)

    # SEO Findings
    seo = result_payload.get("seo") or {}
    story.append(Paragraph(f"SEO Audit (Score: {seo.get('score', 'N/A')}/100)", h2_style))
    seo_rows = [["Check", "Status", "Finding"]]
    for f in (seo.get("findings") or [])[:12]:
        seo_rows.append([_esc(f["title"]), _esc(f["status"].upper()), _esc((f.get("message") or "")[:100])])
    seo_tbl = Table(seo_rows, colWidths=[4.2 * cm, 2.3 * cm, 11.3 * cm])
    seo_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(seo_tbl)

    # Accessibility Summary
    a11y = result_payload.get("accessibility") or {}
    story.append(Paragraph(f"Accessibility Audit (Score: {a11y.get('score', 'N/A')}/100)", h2_style))
    if a11y.get("available"):
        s = a11y.get("summary") or {}
        story.append(Paragraph(
            f"<b>Violations:</b> {s.get('total_violations', 0)} "
            f"(Critical: {s.get('critical', 0)}, Serious: {s.get('serious', 0)}, "
            f"Moderate: {s.get('moderate', 0)}, Minor: {s.get('minor', 0)}) &bull; "
            f"<b>Passed Rules:</b> {a11y.get('passes_count', 0)}",
            body_style,
        ))
        for v in (a11y.get("violations") or [])[:8]:
            story.append(Spacer(1, 3))
            story.append(Paragraph(
                f"&bull; <b>[{_esc(v['impact'].upper())}] {_esc(v['rule_id'])}</b> ({v['nodes_count']} node(s)): {_esc(v.get('help'))}",
                small_style,
            ))
    else:
        story.append(Paragraph(_esc(a11y.get("reason") or "Accessibility audit unavailable."), body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph(f"<i>{_esc(a11y.get('disclaimer', ''))}</i>", small_style))

    # Recommendations
    recs = result_payload.get("recommendations") or []
    story.append(Paragraph("Prioritized Improvement Plan", h2_style))
    story.append(Paragraph(f"<i>Source: {_esc(result_payload.get('recommendations_source', ''))}</i>", small_style))
    story.append(Spacer(1, 4))
    for r in recs[:10]:
        story.append(Paragraph(
            f"<b>#{r.get('fix_order')} [{_esc(r.get('priority'))}] {_esc(r.get('title'))}</b> "
            f"({ _esc(r.get('category')) })<br/>"
            f"{_esc(r.get('what_is_wrong'))} <b>Fix:</b> {_esc(r.get('how_to_fix'))}",
            body_style,
        ))
        story.append(Spacer(1, 5))

    # Enhancements & Compatibility Checklist
    enh = result_payload.get("enhancements") or {}
    if enh.get("available"):
        story.append(Paragraph(
            f"Enhancements &amp; Compatibility Advisor (Readiness: {enh.get('score', 'N/A')}/100)",
            h2_style,
        ))
        story.append(Paragraph(
            f"<b>Present:</b> {enh.get('present_count', 0)} &bull; "
            f"<b>Partial:</b> {enh.get('partial_count', 0)} &bull; "
            f"<b>Missing (To Add):</b> {enh.get('missing_count', 0)}",
            body_style,
        ))
        story.append(Spacer(1, 4))
        for item in (enh.get("top_additions") or [])[:8]:
            story.append(Paragraph(
                f"&bull; <b>[{_esc(item['impact'].upper())} | {_esc(item['group'])}] {_esc(item['title'])}</b>: "
                f"{_esc(item['why'])} <b>Add:</b> {_esc(item['how'])}",
                small_style,
            ))
            story.append(Spacer(1, 3))

    doc.build(story)
    return out_path
