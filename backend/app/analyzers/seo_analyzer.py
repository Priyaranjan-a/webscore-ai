"""SEO Analyzer using BeautifulSoup and SSRF-safe HTTP checks."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.config import get_settings
from app.security.ssrf import filter_same_origin_links, safe_http_get

logger = logging.getLogger(__name__)


async def _fetch_text_resource(url: str, timeout: float = 8.0) -> tuple[bool, int, str]:
    try:
        resp = await safe_http_get(url, timeout=timeout, max_redirects=3, max_bytes=1_000_000)
        return (200 <= resp.status_code < 300), resp.status_code, resp.text[:50_000]
    except Exception:
        return False, 0, ""


async def _check_link_status(url: str) -> tuple[str, int]:
    try:
        resp = await safe_http_get(url, timeout=6.0, max_redirects=3, max_bytes=1_500_000)
        return url, resp.status_code
    except Exception:
        return url, 0


def extract_page_metadata(html: str, url: str, page_title: str = "") -> Dict[str, Any]:
    """Parse HTML metadata, headings, Open Graph tags, JSON-LD, and text snippet."""
    soup = BeautifulSoup(html or "", "lxml")
    title = (soup.title.string.strip() if soup.title and soup.title.string else "") or page_title.strip()

    meta_desc_tag = soup.find("meta", attrs={"name": lambda v: v and v.lower() == "description"})
    meta_description = (meta_desc_tag.get("content") or "").strip() if meta_desc_tag else ""

    canonical_tag = soup.find("link", attrs={"rel": lambda v: v and ("canonical" in ([v] if isinstance(v, str) else v))})
    canonical_url = (canonical_tag.get("href") or "").strip() if canonical_tag else ""

    lang = (soup.html.get("lang") or "").strip() if soup.html else ""
    vp_tag = soup.find("meta", attrs={"name": lambda v: v and v.lower() == "viewport"})
    viewport_meta = (vp_tag.get("content") or "").strip() if vp_tag else ""

    og_tags: Dict[str, str] = {}
    for meta in soup.find_all("meta", attrs={"property": True}):
        prop = str(meta.get("property", "")).lower()
        if prop.startswith("og:"):
            og_tags[prop] = (meta.get("content") or "").strip()

    structured_data: List[Dict[str, Any]] = []
    schema_types: List[str] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = (script.string or script.text or "").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
            structured_data.append(data if isinstance(data, dict) else {"items": data})
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict):
                    t = item.get("@type")
                    if isinstance(t, str):
                        schema_types.append(t)
                    elif isinstance(t, list):
                        schema_types.extend([str(x) for x in t])
        except Exception:
            continue

    headings: Dict[str, List[str]] = {}
    for level in ("h1", "h2", "h3", "h4"):
        headings[level] = [h.get_text(" ", strip=True)[:140] for h in soup.find_all(level) if h.get_text(" ", strip=True)]

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    visible_text = " ".join((soup.get_text(" ", strip=True) or "").split())

    return {
        "url": url,
        "title": title,
        "meta_description": meta_description,
        "canonical_url": canonical_url,
        "lang": lang,
        "viewport_meta": viewport_meta,
        "og_tags": og_tags,
        "schema_types": list(dict.fromkeys(schema_types)),
        "has_structured_data": len(structured_data) > 0,
        "headings": headings,
        "visible_text_sample": visible_text[:4500],
        "word_count": len(visible_text.split()),
    }


async def analyze_seo(html: str, url: str, page_title: str = "") -> Dict[str, Any]:
    """Perform comprehensive SEO audit and deterministic scoring (0-100)."""
    settings = get_settings()
    soup = BeautifulSoup(html or "", "lxml")
    meta = extract_page_metadata(html, url, page_title)

    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"

    findings: List[Dict[str, Any]] = []

    def add(check_key: str, title: str, status: str, value: str | None, message: str, rec: str | None = None, details: dict | None = None):
        findings.append({
            "check_key": check_key,
            "title": title,
            "status": status,  # passed | warning | failed | info
            "value": value,
            "message": message,
            "recommendation": rec,
            "details": details or {},
        })

    # 1. Meta title
    title = meta["title"]
    tlen = len(title)
    if not title:
        add("meta_title", "Meta Title", "failed", "Missing", "Page is missing a <title> tag.", "Add a concise, descriptive <title> between 30 and 60 characters.")
    elif 30 <= tlen <= 65:
        add("meta_title", "Meta Title", "passed", title, f"Good title length ({tlen} characters).")
    elif tlen < 30:
        add("meta_title", "Meta Title", "warning", title, f"Title is short ({tlen} characters). Aim for 30–65 characters.", "Expand the title with relevant keywords and brand name.")
    else:
        add("meta_title", "Meta Title", "warning", title, f"Title is long ({tlen} characters) and may truncate in search results.", "Tighten the title to 60 characters or fewer.")

    # 2. Meta description
    desc = meta["meta_description"]
    dlen = len(desc)
    if not desc:
        add("meta_description", "Meta Description", "failed", "Missing", "No meta description found.", "Add a compelling <meta name=\"description\"> between 120 and 160 characters.")
    elif 70 <= dlen <= 165:
        add("meta_description", "Meta Description", "passed", desc[:180], f"Well-sized meta description ({dlen} characters).")
    elif dlen < 70:
        add("meta_description", "Meta Description", "warning", desc, f"Meta description is short ({dlen} characters).", "Provide a fuller summary (120–160 characters) to improve click-through rate.")
    else:
        add("meta_description", "Meta Description", "warning", desc[:180], f"Meta description is long ({dlen} characters) and may be truncated.", "Shorten to roughly 150–160 characters.")

    # 3. Heading structure
    h1s = meta["headings"].get("h1", [])
    h2s = meta["headings"].get("h2", [])
    if len(h1s) == 0:
        add("headings", "Heading Structure", "failed", "0 H1 tags", "No H1 heading found on the page.", "Add a single clear <h1> describing the primary topic of the page.", {"h1_count": 0, "h2_count": len(h2s)})
    elif len(h1s) == 1:
        add("headings", "Heading Structure", "passed", f"1 H1, {len(h2s)} H2s", f"Single H1 found: \"{h1s[0][:80]}\"", None, {"h1": h1s, "h2_count": len(h2s)})
    else:
        add("headings", "Heading Structure", "warning", f"{len(h1s)} H1 tags", f"Multiple ({len(h1s)}) H1 headings found. One primary H1 is recommended.", "Use a single <h1> for the main title and <h2>–<h4> for subsections.", {"h1": h1s[:5], "h2_count": len(h2s)})

    # 4. Image alt attributes
    imgs = soup.find_all("img")
    missing_alt = 0
    empty_alt = 0
    missing_alt_samples: List[str] = []
    for img in imgs:
        alt = img.get("alt")
        src = (img.get("src") or "")[:100]
        if alt is None:
            missing_alt += 1
            if src and len(missing_alt_samples) < 5:
                missing_alt_samples.append(src)
        elif not str(alt).strip():
            empty_alt += 1
    if len(imgs) == 0:
        add("image_alt", "Image Alt Attributes", "info", "No images", "No <img> elements detected on this page.")
    elif missing_alt == 0:
        add("image_alt", "Image Alt Attributes", "passed", f"{len(imgs)} images checked", f"All {len(imgs)} images have an alt attribute ({empty_alt} decorative empty alt).")
    else:
        status = "failed" if missing_alt > max(2, len(imgs) * 0.3) else "warning"
        add("image_alt", "Image Alt Attributes", status, f"{missing_alt}/{len(imgs)} missing alt", f"{missing_alt} image(s) are missing an alt attribute.", "Add descriptive alt text to informative images and alt=\"\" to purely decorative ones.", {"samples": missing_alt_samples})

    # 5. Canonical URL
    canonical = meta["canonical_url"]
    if canonical:
        add("canonical", "Canonical URL", "passed", canonical, "Canonical link tag is present.")
    else:
        add("canonical", "Canonical URL", "warning", "Missing", "No rel=\"canonical\" link tag found.", "Add <link rel=\"canonical\" href=\"...\"> to avoid duplicate-content indexing issues.")

    # 6. Open Graph tags
    og = meta["og_tags"]
    required_og = [k for k in ("og:title", "og:description", "og:image") if not og.get(k)]
    if len(og) >= 3 and not required_og:
        add("open_graph", "Open Graph Tags", "passed", f"{len(og)} tags", "Essential Open Graph tags (title, description, image) are configured.", None, {"tags": og})
    elif og:
        add("open_graph", "Open Graph Tags", "warning", f"{len(og)} tags", f"Missing recommended Open Graph tags: {', '.join(required_og)}.", "Add og:title, og:description, og:image, and og:url for rich social previews.", {"tags": og, "missing": required_og})
    else:
        add("open_graph", "Open Graph Tags", "failed", "Missing", "No Open Graph meta tags detected.", "Add og:title, og:description, og:image, and og:type tags inside <head>.")

    # 7. Structured data (JSON-LD)
    if meta["has_structured_data"]:
        types_str = ", ".join(meta["schema_types"][:5]) or "JSON-LD present"
        add("structured_data", "Structured Data (JSON-LD)", "passed", types_str, f"Found structured data schema: {types_str}.", None, {"types": meta["schema_types"]})
    else:
        add("structured_data", "Structured Data (JSON-LD)", "warning", "Not found", "No application/ld+json structured data found.", "Add Schema.org JSON-LD (Organization, WebSite, Product, Article, etc.) to enable rich search results.")

    # 8. Language attribute
    if meta["lang"]:
        add("html_lang", "HTML Language", "passed", meta["lang"], f"Document language is declared as '{meta['lang']}'.")
    else:
        add("html_lang", "HTML Language", "warning", "Missing", "<html> tag is missing a lang attribute.", "Set <html lang=\"en\"> (or appropriate BCP 47 language code).")

    # 9. Robots.txt & Sitemap.xml
    robots_url = urljoin(origin, "/robots.txt")
    sitemap_url = urljoin(origin, "/sitemap.xml")
    (robots_ok, robots_status, robots_body), (sitemap_ok, sitemap_status, sitemap_body) = await asyncio.gather(
        _fetch_text_resource(robots_url),
        _fetch_text_resource(sitemap_url),
    )

    if robots_ok and len(robots_body.strip()) > 0:
        add("robots_txt", "robots.txt", "passed", f"HTTP {robots_status}", "robots.txt is accessible and non-empty.")
    else:
        add("robots_txt", "robots.txt", "warning", f"HTTP {robots_status or 'N/A'}", "robots.txt could not be retrieved or is empty.", "Provide a /robots.txt file specifying crawl directives and sitemap location.")

    has_sitemap = sitemap_ok and ("<urlset" in sitemap_body.lower() or "<sitemapindex" in sitemap_body.lower())
    if not has_sitemap and robots_ok and "sitemap:" in robots_body.lower():
        for line in robots_body.splitlines():
            if line.lower().startswith("sitemap:"):
                ref = line.split(":", 1)[1].strip()
                ok2, st2, body2 = await _fetch_text_resource(ref)
                if ok2 and ("<urlset" in body2.lower() or "<sitemapindex" in body2.lower()):
                    has_sitemap = True
                    sitemap_url = ref
                    sitemap_status = st2
                    break

    if has_sitemap:
        add("sitemap_xml", "sitemap.xml", "passed", sitemap_url, "Valid XML sitemap detected.")
    else:
        add("sitemap_xml", "sitemap.xml", "warning", f"HTTP {sitemap_status or 'N/A'}", "No valid XML sitemap found at /sitemap.xml.", "Generate and submit an XML sitemap at /sitemap.xml and reference it in robots.txt.")

    # 10. Internal links & broken link sampling
    anchors = soup.find_all("a", href=True)
    raw_hrefs = [a.get("href", "") for a in anchors]
    base_host = (parsed.hostname or "").lower()
    internal_count = 0
    external_count = 0
    for href in raw_hrefs:
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        abs_url = urljoin(url, href)
        h = (urlparse(abs_url).hostname or "").lower()
        if h == base_host:
            internal_count += 1
        elif h:
            external_count += 1

    add(
        "internal_links",
        "Internal Links",
        "passed" if internal_count > 0 else "warning",
        f"{internal_count} internal, {external_count} external",
        f"Found {internal_count} internal link(s) and {external_count} external link(s) on the page.",
        "Add descriptive internal links to help users and search engines navigate." if internal_count == 0 else None,
    )

    candidate_links = filter_same_origin_links(url, raw_hrefs, limit=min(12, settings.max_links_to_check))
    broken_links: List[Dict[str, Any]] = []
    if candidate_links:
        sem = asyncio.Semaphore(5)

        async def bounded_check(link: str):
            async with sem:
                return await _check_link_status(link)

        results = await asyncio.gather(*(bounded_check(l) for l in candidate_links))
        for link, code in results:
            if code >= 400 or code == 0:
                broken_links.append({"url": link, "status": code})

    if not candidate_links:
        add("broken_links", "Broken Links Check", "info", "0 checked", "No same-origin internal links available to check.")
    elif not broken_links:
        add("broken_links", "Broken Links Check", "passed", f"{len(candidate_links)} checked, 0 broken", f"Checked {len(candidate_links)} internal link(s); none returned error statuses.")
    else:
        add(
            "broken_links",
            "Broken Links Check",
            "failed" if len(broken_links) >= 2 else "warning",
            f"{len(broken_links)} broken of {len(candidate_links)} checked",
            f"{len(broken_links)} sampled internal link(s) failed or returned 4xx/5xx status.",
            "Fix or remove broken internal links and add 301 redirects for moved pages.",
            {"broken_links": broken_links},
        )

    # Deterministic SEO score (0-100) using weighted checks
    weights = {
        "meta_title": 16,
        "meta_description": 14,
        "headings": 12,
        "image_alt": 10,
        "canonical": 8,
        "open_graph": 10,
        "structured_data": 8,
        "html_lang": 4,
        "robots_txt": 5,
        "sitemap_xml": 5,
        "internal_links": 4,
        "broken_links": 4,
    }
    status_factor = {"passed": 1.0, "warning": 0.55, "failed": 0.0, "info": 1.0}
    total_weight = 0.0
    earned = 0.0
    for f in findings:
        w = weights.get(f["check_key"], 0)
        if f["status"] == "info":
            continue
        total_weight += w
        earned += w * status_factor.get(f["status"], 0.0)

    score = round((earned / total_weight) * 100, 1) if total_weight > 0 else None

    passed_count = sum(1 for f in findings if f["status"] == "passed")
    warning_count = sum(1 for f in findings if f["status"] == "warning")
    failed_count = sum(1 for f in findings if f["status"] == "failed")

    return {
        "score": score,
        "passed_count": passed_count,
        "warning_count": warning_count,
        "failed_count": failed_count,
        "findings": findings,
        "metadata": meta,
        "internal_links_count": internal_count,
        "external_links_count": external_count,
        "broken_links": broken_links,
    }
