"""OpenAI integration for website classification, vision UI/UX analysis, and recommendations.

Strict honesty rule:
- When OPENAI_API_KEY is configured, calls OpenAI models on real screenshots and real findings.
- When OPENAI_API_KEY is NOT configured, never fabricates AI vision scores or fake AI reviews.
  - Classification uses transparent deterministic heuristics (clearly labeled).
  - UI/UX AI Vision score is returned as unavailable with a clear reason, alongside real DOM design metrics.
  - Recommendations are generated directly from ACTUAL failed checks/violations (clearly labeled as rule-based).
"""

from __future__ import annotations

import base64
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from app.config import get_settings

logger = logging.getLogger(__name__)

SUPPORTED_CATEGORIES = [
    "E-commerce",
    "Portfolio",
    "Business",
    "SaaS",
    "Educational",
    "Blog",
    "News",
    "Entertainment",
    "Social Media",
    "Landing Page",
    "Government",
    "Other",
]


def _encode_image_b64(file_path: Optional[str]) -> Optional[str]:
    if not file_path:
        return None
    p = Path(file_path)
    if not p.exists():
        return None
    data = p.read_bytes()
    # Keep payload reasonable (< 4MB)
    if len(data) > 4_000_000:
        return None
    return base64.b64encode(data).decode("ascii")


def _extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            try:
                obj = json.loads(match.group(0))
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None
    return None


def _heuristic_classify(url: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic keyword/structure website classifier used when OpenAI API is unavailable."""
    domain = (urlparse(url).hostname or "").lower()
    text = " ".join([
        metadata.get("title", ""),
        metadata.get("meta_description", ""),
        " ".join(metadata.get("headings", {}).get("h1", [])),
        " ".join(metadata.get("headings", {}).get("h2", [])[:6]),
        metadata.get("visible_text_sample", "")[:2500],
        " ".join(metadata.get("schema_types", [])),
    ]).lower()

    if domain.endswith((".gov", ".gov.in", ".gov.uk", ".mil")):
        return {
            "category": "Government",
            "purpose": f"Official public-sector or government portal at {domain}.",
            "industry": "Government / Public Sector",
            "target_audience": "Citizens, residents, and organizations seeking official services or records.",
            "confidence": 0.92,
            "source": "heuristic",
            "note": "Classified using domain/content heuristics. Configure OPENAI_API_KEY for AI classification.",
        }
    if domain.endswith((".edu", ".ac.in", ".ac.uk")):
        return {
            "category": "Educational",
            "purpose": f"Academic or educational institution portal at {domain}.",
            "industry": "Education",
            "target_audience": "Students, educators, researchers, and prospective applicants.",
            "confidence": 0.9,
            "source": "heuristic",
            "note": "Classified using domain/content heuristics. Configure OPENAI_API_KEY for AI classification.",
        }

    rules: List[tuple[str, str, List[str]]] = [
        ("E-commerce", "Retail / E-commerce", ["add to cart", "shopping cart", "checkout", "free shipping", "wishlist", "buy now", "product", "in stock", "store"]),
        ("SaaS", "Software / Cloud Technology", ["pricing", "free trial", "sign up", "dashboard", "api", "integrations", "enterprise", "workspace", "automation", "saas", "workflow"]),
        ("News", "Media & Journalism", ["breaking news", "latest news", "headlines", "editorial", "world news", "politics", "opinion", "journalist", "edition"]),
        ("Blog", "Publishing / Content", ["blog", "read more", "posted on", "author", "articles", "comments", "subscribe to newsletter", "min read"]),
        ("Educational", "Education & Learning", ["courses", "curriculum", "online course", "students", "university", "tutorials", "enrollment", "academy", "syllabus", "certification"]),
        ("Portfolio", "Creative / Personal Services", ["portfolio", "case studies", "selected work", "my work", "hire me", "freelance", "designer", "photographer", "resume"]),
        ("Entertainment", "Media & Entertainment", ["watch now", "stream", "movies", "trailer", "episodes", "music", "podcasts", "games", "tickets"]),
        ("Social Media", "Social Networking", ["followers", "following", "trending", "create post", "messages", "community", "share photos", "feed"]),
        ("Business", "Corporate / B2B Services", ["our services", "about us", "contact us", "clients", "consulting", "solutions", "headquarters", "careers", "leadership"]),
        ("Landing Page", "Marketing / Product Launch", ["get started", "book a demo", "join waitlist", "early access", "request demo", "launch"]),
    ]

    best_cat = "Other"
    best_ind = "General Web"
    best_score = 0
    for cat, ind, keywords in rules:
        hits = sum(1 for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", text))
        if hits > best_score:
            best_score = hits
            best_cat = cat
            best_ind = ind

    confidence = round(min(0.84, 0.35 + best_score * 0.1), 2) if best_score > 0 else 0.30
    purpose = metadata.get("meta_description") or (
        f"Web property presenting {metadata.get('title') or domain}."
    )

    return {
        "category": best_cat,
        "purpose": purpose[:280],
        "industry": best_ind,
        "target_audience": "General web visitors relevant to the detected category (inferred heuristically).",
        "confidence": confidence,
        "source": "heuristic",
        "note": "Classified using content and schema heuristics. Configure OPENAI_API_KEY for AI classification.",
    }


async def classify_website(url: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    settings = get_settings()
    if not settings.openai_configured:
        return _heuristic_classify(url, metadata)

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.openai_api_key.strip(), timeout=30.0)
        prompt = f"""Classify the following publicly accessible website based ONLY on the extracted real data below.
Return a strict JSON object with keys:
- category: one of {json.dumps(SUPPORTED_CATEGORIES)}
- purpose: concise 1-2 sentence explanation of the website's purpose
- industry: short industry name
- target_audience: who this website appears to serve (or "Unable to determine" if unclear)
- confidence: float between 0.0 and 1.0

URL: {url}
Title: {metadata.get('title', '')}
Meta Description: {metadata.get('meta_description', '')}
Schema.org types: {metadata.get('schema_types', [])}
H1 headings: {metadata.get('headings', {}).get('h1', [])[:5]}
H2 headings: {metadata.get('headings', {}).get('h2', [])[:8]}
Visible text sample: {metadata.get('visible_text_sample', '')[:2500]}
"""
        resp = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": "You are an expert web analyst. Respond with valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=350,
        )
        parsed = _extract_json_object(resp.choices[0].message.content or "")
        if not parsed:
            return _heuristic_classify(url, metadata)
        cat = parsed.get("category", "Other")
        if cat not in SUPPORTED_CATEGORIES:
            cat = "Other"
        conf = parsed.get("confidence", 0.5)
        try:
            conf = max(0.0, min(1.0, float(conf)))
        except Exception:
            conf = 0.5
        return {
            "category": cat,
            "purpose": str(parsed.get("purpose", "")),
            "industry": str(parsed.get("industry", "General Web")),
            "target_audience": str(parsed.get("target_audience", "Unable to determine")),
            "confidence": round(conf, 2),
            "source": f"openai ({settings.openai_model})",
            "note": None,
        }
    except Exception as exc:
        logger.warning("OpenAI classification failed (%s); falling back to heuristic.", exc)
        fallback = _heuristic_classify(url, metadata)
        fallback["note"] = f"OpenAI classification failed ({type(exc).__name__}); used heuristic classifier instead."
        return fallback


async def analyze_ui_ux_with_vision(
    url: str,
    design_signals: Dict[str, Any],
    screenshot_files: Dict[str, str],
) -> Dict[str, Any]:
    """Use OpenAI vision model on real desktop & mobile screenshots for UI/UX critique."""
    settings = get_settings()
    if not settings.openai_configured:
        return {
            "available": False,
            "score": None,
            "reason": (
                "AI Vision UI/UX scoring is unavailable because OPENAI_API_KEY is not configured on the server. "
                "Real DOM-measured typography, color palette, image, and button signals are still displayed below."
            ),
            "source": "DOM Signals Only (AI Vision Unavailable)",
            "positive_observations": [],
            "design_problems": [],
            "interaction_testing_needed": [
                "Keyboard navigation focus order, hover/active states, modal/dropdown usability, and form validation require interactive testing."
            ],
            "recommendations": [],
            "suggested_colors": [],
            "typography_suggestions": [],
            "criteria_scores": {},
            "design_signals": design_signals,
        }

    desktop_b64 = _encode_image_b64(screenshot_files.get("desktop"))
    mobile_b64 = _encode_image_b64(screenshot_files.get("mobile"))

    if not desktop_b64:
        return {
            "available": False,
            "score": None,
            "reason": "Desktop screenshot was not available for AI vision analysis.",
            "source": "Unavailable",
            "positive_observations": [],
            "design_problems": [],
            "interaction_testing_needed": [],
            "recommendations": [],
            "suggested_colors": [],
            "typography_suggestions": [],
            "criteria_scores": {},
            "design_signals": design_signals,
        }

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.openai_api_key.strip(), timeout=55.0)
        user_content: List[Dict[str, Any]] = [
            {
                "type": "text",
                "text": f"""Evaluate the UI/UX design of {url} from the attached real desktop and mobile screenshots plus measured DOM signals below.
Clearly separate visual observations from issues that require actual interaction testing.

Measured DOM Signals:
{json.dumps(design_signals, indent=2)}

Return a strict JSON object with keys:
- score: integer 0-100 reflecting visual UI/UX quality
- criteria_scores: object with 0-100 integers for keys: color_combinations, typography, spacing_alignment, visual_hierarchy, navigation, button_visibility, layout_consistency, readability
- positive_observations: array of concise strings (observed directly in screenshots)
- design_problems: array of concise strings (visual issues observed directly in screenshots)
- interaction_testing_needed: array of concise strings (aspects that cannot be verified from static screenshots and require real interaction testing)
- recommendations: array of specific improvement strings
- suggested_colors: array of objects {{"name": str, "hex": str, "usage": str}} (3-5 harmonious suggestions)
- typography_suggestions: array of concise strings
""",
            },
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{desktop_b64}", "detail": "high"},
            },
        ]
        if mobile_b64:
            user_content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{mobile_b64}", "detail": "low"},
                }
            )

        resp = await client.chat.completions.create(
            model=settings.openai_vision_model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a senior product designer and UX auditor. Base every critique strictly on the provided screenshots and measurements. Return valid JSON only.",
                },
                {"role": "user", "content": user_content},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=1200,
        )
        parsed = _extract_json_object(resp.choices[0].message.content or "")
        if not parsed:
            raise ValueError("Model returned unparseable JSON.")
        score = float(parsed.get("score", 0))
        score = round(max(0.0, min(100.0, score)), 1)

        return {
            "available": True,
            "score": score,
            "reason": None,
            "source": f"OpenAI Vision ({settings.openai_vision_model})",
            "criteria_scores": parsed.get("criteria_scores") or {},
            "positive_observations": parsed.get("positive_observations") or [],
            "design_problems": parsed.get("design_problems") or [],
            "interaction_testing_needed": parsed.get("interaction_testing_needed") or [],
            "recommendations": parsed.get("recommendations") or [],
            "suggested_colors": parsed.get("suggested_colors") or [],
            "typography_suggestions": parsed.get("typography_suggestions") or [],
            "design_signals": design_signals,
        }
    except Exception as exc:
        logger.warning("OpenAI Vision UI/UX analysis failed: %s", exc)
        return {
            "available": False,
            "score": None,
            "reason": f"AI Vision analysis failed: {exc}",
            "source": "Unavailable (OpenAI Vision Error)",
            "positive_observations": [],
            "design_problems": [],
            "interaction_testing_needed": [],
            "recommendations": [],
            "suggested_colors": [],
            "typography_suggestions": [],
            "criteria_scores": {},
            "design_signals": design_signals,
        }


def _rule_based_recommendations(
    perf: Dict[str, Any],
    seo: Dict[str, Any],
    mobile: Dict[str, Any],
    a11y: Dict[str, Any],
    ui_ux: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Build concrete, evidence-based recommendations strictly from ACTUAL scan findings."""
    recs: List[Dict[str, Any]] = []

    def add(priority: str, category: str, title: str, wrong: str, why: str, impact: str, fix: str, code: str | None = None, lang: str | None = None):
        recs.append({
            "priority": priority,
            "category": category,
            "title": title,
            "what_is_wrong": wrong,
            "why_it_matters": why,
            "user_impact": impact,
            "how_to_fix": fix,
            "code_example": code,
            "code_language": lang,
            "source": "rule_based",
        })

    # 1. Accessibility critical/serious violations
    for v in (a11y.get("violations") or [])[:5]:
        imp = (v.get("impact") or "minor").lower()
        prio = "Critical" if imp == "critical" else ("High" if imp == "serious" else "Medium")
        sample = ""
        if v.get("sample_nodes"):
            sample = v["sample_nodes"][0].get("html", "")
        add(
            prio,
            "Accessibility",
            f"Fix axe-core rule: {v.get('rule_id')}",
            f"{v.get('help')} ({v.get('nodes_count', 0)} affected element(s)).",
            v.get("description", "Fails automated WCAG accessibility check."),
            "Users relying on screen readers, keyboard navigation, or sufficient contrast may be blocked from using this content.",
            f"Inspect the affected DOM nodes and remediate per Deque guidance: {v.get('help_url') or 'axe documentation'}.",
            sample or None,
            "html" if sample else None,
        )

    # 2. Mobile overflow / viewport
    if mobile.get("available"):
        if not mobile.get("has_viewport_meta"):
            add(
                "Critical",
                "Mobile Responsiveness",
                "Add Responsive Viewport Meta Tag",
                "The page is missing a responsive viewport meta tag.",
                "Without width=device-width, mobile browsers zoom out and render desktop layouts.",
                "Mobile visitors must pinch-to-zoom to read text and tap buttons.",
                "Add the viewport meta tag inside the HTML <head> element.",
                '<meta name="viewport" content="width=device-width, initial-scale=1.0" />',
                "html",
            )
        if mobile.get("overflow_viewports"):
            add(
                "High",
                "Mobile Responsiveness",
                "Eliminate Horizontal Scroll Overflow",
                f"Horizontal overflow detected on: {', '.join(mobile['overflow_viewports'])}.",
                "Elements wider than the viewport break responsive layouts on phones and tablets.",
                "Users experience awkward sideways scrolling and clipped buttons or text.",
                "Constrain media and container widths, avoid fixed pixel widths on wrappers, and use flex/grid wrapping.",
                "img, video, iframe { max-width: 100%; height: auto; }\n.container { width: 100%; max-width: 1200px; box-sizing: border-box; }",
                "css",
            )

    # 3. Performance problems
    for p in (perf.get("problems") or [])[:4]:
        title = p.get("title", "Performance issue")
        detail = p.get("detail", "")
        prio = "High" if p.get("severity") == "high" else "Medium"
        code = None
        lang = None
        if "Image" in title:
            code = '<img src="hero.webp" alt="Descriptive text" width="1200" height="630" loading="lazy" decoding="async" />'
            lang = "html"
        elif "LCP" in title:
            code = '<link rel="preload" as="image" href="/hero.webp" fetchpriority="high" />'
            lang = "html"
        elif "CLS" in title:
            code = ".media-frame { aspect-ratio: 16 / 9; width: 100%; overflow: hidden; }"
            lang = "css"
        elif "JavaScript" in title or "Blocking" in title:
            code = '<script src="/assets/analytics.js" defer></script>'
            lang = "html"
        add(
            prio,
            "Performance",
            title,
            f"Measured issue: {detail}." if detail else title,
            "Slow rendering and heavy payloads degrade Core Web Vitals and search ranking.",
            "Visitors are more likely to bounce before the page finishes loading or becomes responsive.",
            "Optimize the resource bottleneck identified in the performance breakdown.",
            code,
            lang,
        )

    # 4. SEO failed/warning checks
    for f in (seo.get("findings") or []):
        if f["status"] == "failed":
            code = None
            lang = None
            key = f["check_key"]
            if key == "meta_description":
                code = '<meta name="description" content="Concise 120–160 character summary of your page value." />'
                lang = "html"
            elif key == "meta_title":
                code = "<title>Primary Keyword – Brand Name</title>"
                lang = "html"
            elif key == "headings":
                code = "<h1>Clear Primary Page Heading</h1>"
                lang = "html"
            elif key == "open_graph":
                code = '<meta property="og:title" content="Page Title" />\n<meta property="og:description" content="Page summary" />\n<meta property="og:image" content="https://example.com/preview.jpg" />'
                lang = "html"
            elif key == "image_alt":
                code = '<img src="product.webp" alt="Clear description of what the image shows" />'
                lang = "html"
            add(
                "High",
                "SEO",
                f"Resolve SEO issue: {f['title']}",
                f["message"],
                "Missing core SEO elements reduce search engine understanding and snippet click-through rate.",
                "Fewer users discover the site organically or see poor previews when shared on social media.",
                f.get("recommendation") or "Update the HTML metadata accordingly.",
                code,
                lang,
            )

    for f in (seo.get("findings") or []):
        if f["status"] == "warning" and len(recs) < 12:
            add(
                "Low" if f["check_key"] in ("robots_txt", "sitemap_xml") else "Medium",
                "SEO",
                f"Improve SEO check: {f['title']}",
                f["message"],
                "Addressing warnings improves crawlability, indexing consistency, and rich-result eligibility.",
                "Helps search engines surface the right canonical URL and display richer snippets.",
                f.get("recommendation") or "Review and refine this SEO tag.",
                '<link rel="canonical" href="https://example.com/page" />' if f["check_key"] == "canonical" else None,
                "html" if f["check_key"] == "canonical" else None,
            )

    # 5. DOM design signals
    ds = ui_ux.get("design_signals") or {}
    if ds.get("broken_images", 0) > 0:
        add(
            "High",
            "UI/UX Design",
            "Fix Broken Visible Images",
            f"Detected {ds['broken_images']} visible <img> element(s) that failed to load.",
            "Broken images undermine visual credibility and leave empty placeholders.",
            "Visitors encounter broken media icons and incomplete visual context.",
            "Verify image URLs, MIME types, and server availability; add fallback handling if dynamic.",
            None,
            None,
        )

    # Order by priority
    prio_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    recs.sort(key=lambda r: prio_rank.get(r["priority"], 9))
    for i, r in enumerate(recs, start=1):
        r["fix_order"] = i

    return recs[:14]


async def generate_recommendations(
    url: str,
    classification: Dict[str, Any],
    ui_ux: Dict[str, Any],
    perf: Dict[str, Any],
    seo: Dict[str, Any],
    mobile: Dict[str, Any],
    a11y: Dict[str, Any],
) -> tuple[List[Dict[str, Any]], str]:
    """Generate prioritized actionable recommendations strictly grounded in actual findings."""
    settings = get_settings()
    if not settings.openai_configured:
        return (
            _rule_based_recommendations(perf, seo, mobile, a11y, ui_ux),
            "Rule-based from actual scan findings (configure OPENAI_API_KEY for AI-enriched recommendations)",
        )

    compact_findings = {
        "url": url,
        "category": classification.get("category"),
        "ui_ux_problems": ui_ux.get("design_problems", [])[:6],
        "performance_source": perf.get("source"),
        "performance_metrics": {
            "score": perf.get("performance_score"),
            "lcp_ms": perf.get("lcp_ms"),
            "fcp_ms": perf.get("fcp_ms"),
            "cls": perf.get("cls"),
            "tbt_ms": perf.get("tbt_ms"),
            "ttfb_ms": perf.get("ttfb_ms"),
        },
        "performance_problems": perf.get("problems", [])[:6],
        "seo_issues": [
            {"check": f["title"], "status": f["status"], "message": f["message"]}
            for f in seo.get("findings", [])
            if f["status"] in ("failed", "warning")
        ][:10],
        "mobile_issues": mobile.get("issues", [])[:8],
        "accessibility_violations": [
            {"rule_id": v["rule_id"], "impact": v["impact"], "help": v["help"], "nodes_count": v["nodes_count"]}
            for v in a11y.get("violations", [])[:8]
        ],
    }

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.openai_api_key.strip(), timeout=45.0)
        prompt = f"""You are WebScore AI's senior engineering advisor. Based STRICTLY on the real scan findings below, generate 6 to 10 prioritized recommendations explaining:
- What is wrong?
- Why is it a problem?
- How does it affect users?
- How can it be fixed?
- What should be fixed first?

Do NOT invent problems not present in the findings. Return strict JSON:
{{
  "recommendations": [
    {{
      "priority": "Critical" | "High" | "Medium" | "Low",
      "category": "UI/UX Design" | "Performance" | "SEO" | "Mobile Responsiveness" | "Accessibility",
      "title": "Short action-oriented title",
      "what_is_wrong": "...",
      "why_it_matters": "...",
      "user_impact": "...",
      "how_to_fix": "...",
      "fix_order": 1,
      "code_example": "optional short snippet or null",
      "code_language": "html" | "css" | "javascript" | null
    }}
  ]
}}

Actual scan findings:
{json.dumps(compact_findings, indent=2)}
"""
        resp = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": "Return valid JSON only. Never fabricate findings."},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=1800,
        )
        parsed = _extract_json_object(resp.choices[0].message.content or "")
        recs = parsed.get("recommendations") if parsed else None
        if not isinstance(recs, list) or not recs:
            raise ValueError("Empty recommendations returned.")

        clean_recs: List[Dict[str, Any]] = []
        for idx, r in enumerate(recs[:12], start=1):
            prio = r.get("priority", "Medium")
            if prio not in ("Critical", "High", "Medium", "Low"):
                prio = "Medium"
            clean_recs.append({
                "priority": prio,
                "category": str(r.get("category", "General")),
                "title": str(r.get("title", f"Improvement #{idx}")),
                "what_is_wrong": str(r.get("what_is_wrong", "")),
                "why_it_matters": str(r.get("why_it_matters", "")),
                "user_impact": str(r.get("user_impact", "")),
                "how_to_fix": str(r.get("how_to_fix", "")),
                "fix_order": int(r.get("fix_order") or idx),
                "code_example": r.get("code_example") or None,
                "code_language": r.get("code_language") or None,
                "source": f"openai ({settings.openai_model})",
            })
        clean_recs.sort(key=lambda x: x["fix_order"])
        return clean_recs, f"OpenAI ({settings.openai_model})"
    except Exception as exc:
        logger.warning("OpenAI recommendation generation failed: %s", exc)
        return (
            _rule_based_recommendations(perf, seo, mobile, a11y, ui_ux),
            f"Rule-based fallback (OpenAI error: {type(exc).__name__})",
        )
