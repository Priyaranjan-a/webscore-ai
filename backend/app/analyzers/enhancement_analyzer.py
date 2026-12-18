"""Enhancement & Compatibility Advisor analyzer.

Inspects real HTTP response headers, HTML <head>, DOM elements, assets, and UX features
to tell site owners exactly what to add next to make their site smoother, more compatible,
more secure, and more complete. Zero fabricated data: every check inspects real signals.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup


def _header(headers: Dict[str, str], name: str) -> str:
    target = name.lower()
    for k, v in headers.items():
        if k.lower() == target:
            return str(v or "")
    return ""


def _build_item(
    key: str,
    group: str,
    title: str,
    status: str,  # present | missing | partial
    impact: str,  # High | Medium | Low
    why: str,
    how: str,
    current_value: Optional[str] = None,
    snippet: Optional[str] = None,
    snippet_lang: str = "html",
) -> Dict[str, Any]:
    return {
        "key": key,
        "group": group,
        "title": title,
        "status": status,
        "impact": impact,
        "why": why,
        "how": how,
        "current_value": current_value,
        "snippet": snippet,
        "snippet_lang": snippet_lang,
    }


def analyze_enhancements(
    url: str,
    html: str,
    response_headers: Optional[Dict[str, str]] = None,
    category: str = "Other",
) -> Dict[str, Any]:
    """Run deterministic feature, smoothness, compatibility, and security-header checks."""
    headers = response_headers or {}
    soup = BeautifulSoup(html or "", "lxml")
    parsed = urlparse(url)
    is_https = parsed.scheme.lower() == "https"
    html_lower = (html or "").lower()
    text_lower = " ".join(soup.get_text(" ", strip=True).split()).lower()

    items: List[Dict[str, Any]] = []

    # ==========================================================
    # 1. COMPATIBILITY & PWA READINESS
    # ==========================================================
    has_charset = bool(
        soup.find("meta", attrs={"charset": True})
        or soup.find("meta", attrs={"http-equiv": lambda v: v and v.lower() == "content-type"})
    )
    items.append(_build_item(
        "charset_utf8", "Compatibility", "UTF-8 Character Encoding",
        "present" if has_charset else "missing", "High",
        "Prevents garbled symbols, emojis, and international text across all browsers.",
        "Add <meta charset=\"UTF-8\"> as the first tag inside <head>.",
        "Declared" if has_charset else "Not declared",
        '<meta charset="UTF-8" />', "html",
    ))

    vp_tag = soup.find("meta", attrs={"name": lambda v: v and v.lower() == "viewport"})
    vp_val = (vp_tag.get("content") or "").strip() if vp_tag else ""
    items.append(_build_item(
        "viewport_meta", "Compatibility", "Responsive Viewport Tag",
        "present" if "width=device-width" in vp_val.lower() else "missing", "High",
        "Ensures phones and tablets render your layout at true device width without zooming out.",
        "Add the standard responsive viewport meta tag inside <head>.",
        vp_val or "Missing",
        '<meta name="viewport" content="width=device-width, initial-scale=1.0" />', "html",
    ))

    icon_tag = soup.find("link", attrs={"rel": lambda v: v and ("icon" in " ".join(v if isinstance(v, list) else [v]).lower())})
    apple_icon = soup.find("link", attrs={"rel": lambda v: v and "apple-touch-icon" in " ".join(v if isinstance(v, list) else [v]).lower()})
    if icon_tag and apple_icon:
        icon_status = "present"
        icon_val = "Favicon + Apple Touch Icon"
    elif icon_tag:
        icon_status = "partial"
        icon_val = "Favicon present; missing Apple Touch Icon"
    else:
        icon_status = "missing"
        icon_val = "Missing"
    items.append(_build_item(
        "favicons", "Compatibility", "Favicon & Apple Touch Icon",
        icon_status, "Medium",
        "Improves tab recognition, bookmarks, and iOS home-screen shortcut quality.",
        "Provide an SVG/PNG favicon and a 180×180 Apple Touch Icon.",
        icon_val,
        '<link rel="icon" type="image/svg+xml" href="/favicon.svg" />\n<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />',
        "html",
    ))

    manifest_tag = soup.find("link", attrs={"rel": lambda v: v and "manifest" in " ".join(v if isinstance(v, list) else [v]).lower()})
    items.append(_build_item(
        "web_manifest", "Compatibility", "Web App Manifest (PWA Support)",
        "present" if manifest_tag else "missing", "Low",
        "Lets users install your site as an app on Android/desktop with branded splash icons.",
        "Add a manifest.json file and link it from <head>.",
        (manifest_tag.get("href") if manifest_tag else None) or "Missing",
        '<link rel="manifest" href="/manifest.webmanifest" />', "html",
    ))

    theme_color = soup.find("meta", attrs={"name": lambda v: v and v.lower() == "theme-color"})
    items.append(_build_item(
        "theme_color", "Compatibility", "Mobile Browser Theme Color",
        "present" if theme_color else "missing", "Low",
        "Tints mobile browser address bars to match your brand for a native app feel.",
        "Declare theme-color meta tags for light and dark schemes.",
        (theme_color.get("content") if theme_color else None) or "Missing",
        '<meta name="theme-color" content="#0B1121" media="(prefers-color-scheme: dark)" />\n<meta name="theme-color" content="#FFFFFF" media="(prefers-color-scheme: light)" />',
        "html",
    ))

    has_dark_support = (
        bool(soup.find("meta", attrs={"name": lambda v: v and v.lower() == "color-scheme"}))
        or "prefers-color-scheme" in html_lower
        or 'class="dark"' in html_lower
    )
    items.append(_build_item(
        "dark_mode", "Compatibility", "Dark Mode / Color-Scheme Support",
        "present" if has_dark_support else "missing", "Low",
        "Adapts gracefully to users' OS appearance preference and reduces eye strain at night.",
        "Add a color-scheme meta tag and CSS prefers-color-scheme styles or a theme toggle.",
        "Signals detected" if has_dark_support else "Not detected in HTML",
        '<meta name="color-scheme" content="light dark" />', "html",
    ))

    tw_card = soup.find("meta", attrs={"name": lambda v: v and v.lower() == "twitter:card"})
    items.append(_build_item(
        "twitter_card", "Compatibility", "X / Twitter Card Metadata",
        "present" if tw_card else "missing", "Medium",
        "Ensures shared links render crisp image previews on X/Twitter, Slack, and Discord.",
        "Add twitter:card, twitter:title, twitter:description, and twitter:image meta tags.",
        (tw_card.get("content") if tw_card else None) or "Missing",
        '<meta name="twitter:card" content="summary_large_image" />\n<meta name="twitter:title" content="Your Page Title" />\n<meta name="twitter:image" content="https://example.com/preview.jpg" />',
        "html",
    ))

    # ==========================================================
    # 2. SMOOTHNESS & SPEED ENHANCEMENTS
    # ==========================================================
    imgs = soup.find_all("img")
    if imgs:
        modern_count = sum(
            1 for img in imgs
            if any(ext in (img.get("src") or "").lower() or ext in (img.get("srcset") or "").lower()
                   for ext in (".webp", ".avif", ".svg"))
        )
        lazy_count = sum(1 for img in imgs if (img.get("loading") or "").lower() == "lazy")
        sized_count = sum(1 for img in imgs if img.get("width") and img.get("height"))

        items.append(_build_item(
            "modern_images", "Smoothness", "Modern Image Formats (WebP / AVIF)",
            "present" if modern_count == len(imgs) else ("partial" if modern_count > 0 else "missing"),
            "High",
            "WebP and AVIF cut image transfer sizes by 25–50% for noticeably smoother loading.",
            "Serve responsive <picture> elements with AVIF/WebP sources and JPEG/PNG fallback.",
            f"{modern_count}/{len(imgs)} image(s) use WebP/AVIF/SVG",
            '<picture>\n  <source srcset="/hero.avif" type="image/avif" />\n  <source srcset="/hero.webp" type="image/webp" />\n  <img src="/hero.jpg" alt="Hero preview" width="1200" height="630" />\n</picture>',
            "html",
        ))

        items.append(_build_item(
            "lazy_loading", "Smoothness", "Native Image Lazy Loading",
            "present" if lazy_count > 0 or len(imgs) <= 2 else "missing", "Medium",
            "Defers off-screen images so initial page paint and scrolling feel instant.",
            "Add loading=\"lazy\" decoding=\"async\" to below-the-fold images.",
            f"{lazy_count}/{len(imgs)} image(s) lazy-loaded",
            '<img src="/gallery.webp" alt="Gallery item" loading="lazy" decoding="async" />',
            "html",
        ))

        items.append(_build_item(
            "img_dimensions", "Smoothness", "Explicit Image Dimensions (Zero CLS)",
            "present" if sized_count == len(imgs) else ("partial" if sized_count > 0 else "missing"),
            "High",
            "Prevents jarring content jumps while images load (improves Cumulative Layout Shift).",
            "Add width and height attributes (or CSS aspect-ratio) to every <img> tag.",
            f"{sized_count}/{len(imgs)} image(s) specify width & height",
            '<img src="/card.webp" alt="Card" width="640" height="360" style="height:auto;max-width:100%" />',
            "html",
        ))

    resource_hints = soup.find_all(
        "link",
        attrs={"rel": lambda v: v and any(h in " ".join(v if isinstance(v, list) else [v]).lower() for h in ("preconnect", "preload", "dns-prefetch"))},
    )
    items.append(_build_item(
        "resource_hints", "Smoothness", "Resource Hints (Preconnect / Preload)",
        "present" if resource_hints else "missing", "Medium",
        "Warms up DNS/TLS connections early and prioritizes hero fonts or images for snappier rendering.",
        "Add preconnect for external font/CDN origins and preload your critical hero asset.",
        f"{len(resource_hints)} hint tag(s) found",
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n<link rel="preload" as="image" href="/hero.webp" fetchpriority="high" />',
        "html",
    ))

    encoding = _header(headers, "content-encoding").lower()
    if headers:
        has_comp = any(c in encoding for c in ("br", "gzip", "zstd"))
        items.append(_build_item(
            "http_compression", "Smoothness", "HTTP Compression (Brotli / Gzip)",
            "present" if has_comp else "missing", "High",
            "Compresses HTML, CSS, and JS over the wire to drastically cut load time on mobile networks.",
            "Enable Brotli (preferred) or Gzip compression on your web server or CDN.",
            encoding or "Not detected in headers",
            "Content-Encoding: br", "text",
        ))

        cache_ctrl = _header(headers, "cache-control")
        items.append(_build_item(
            "cache_control", "Smoothness", "HTTP Cache-Control Header",
            "present" if cache_ctrl else "missing", "Medium",
            "Lets returning visitors load pages and assets smoothly from browser/CDN cache.",
            "Configure Cache-Control headers for HTML (short/revalidate) and static assets (immutable long TTL).",
            cache_ctrl[:80] if cache_ctrl else "Missing",
            "Cache-Control: public, max-age=31536000, immutable", "text",
        ))

    # ==========================================================
    # 3. SECURITY & TRUST HEADERS
    # ==========================================================
    items.append(_build_item(
        "https", "Security & Trust", "HTTPS Encryption",
        "present" if is_https else "missing", "High",
        "Required for browser trust, HTTP/2 speed, PWA APIs, and search ranking.",
        "Redirect all HTTP traffic permanently (301) to HTTPS.",
        parsed.scheme.upper(),
        "return 301 https://$host$request_uri;", "text",
    ))

    if headers:
        sec_headers = [
            ("hsts", "Strict-Transport-Security (HSTS)", "strict-transport-security", "High",
             "Forces browsers to always connect via HTTPS, preventing downgrade attacks.",
             "Strict-Transport-Security: max-age=31536000; includeSubDomains; preload"),
            ("csp", "Content-Security-Policy (CSP)", "content-security-policy", "High",
             "Mitigates XSS and code-injection attacks by restricting trusted script/style origins.",
             "Content-Security-Policy: default-src 'self'; img-src 'self' https: data:;"),
            ("xcto", "X-Content-Type-Options: nosniff", "x-content-type-options", "Medium",
             "Stops browsers from MIME-sniffing files into executable scripts.",
             "X-Content-Type-Options: nosniff"),
            ("referrer_policy", "Referrer-Policy Header", "referrer-policy", "Low",
             "Protects visitor privacy by limiting URL path leakage to external websites.",
             "Referrer-Policy: strict-origin-when-cross-origin"),
            ("permissions_policy", "Permissions-Policy Header", "permissions-policy", "Low",
             "Explicitly limits camera, microphone, and geolocation access for embedded scripts.",
             "Permissions-Policy: camera=(), microphone=(), geolocation=()"),
        ]
        for key, title, hdr_name, impact, why, example in sec_headers:
            val = _header(headers, hdr_name)
            items.append(_build_item(
                key, "Security & Trust", title,
                "present" if val else "missing", impact,
                why, f"Set the {hdr_name} HTTP response header at your server, proxy, or CDN.",
                (val[:90] + ("…" if len(val) > 90 else "")) if val else "Missing",
                example, "text",
            ))

    # ==========================================================
    # 4. UX & FEATURE ENHANCEMENTS
    # ==========================================================
    has_skip_link = bool(
        soup.find("a", href=lambda h: h and str(h).startswith("#") and any(k in str(h).lower() for k in ("main", "content", "skip")))
        or "skip to content" in text_lower
        or "skip to main" in text_lower
    )
    items.append(_build_item(
        "skip_link", "UX & Features", "Skip-to-Content Accessibility Link",
        "present" if has_skip_link else "missing", "Medium",
        "Lets keyboard and screen-reader users bypass repetitive navigation menus smoothly.",
        "Place a visually-hidden-until-focused skip link at the top of <body>.",
        "Found" if has_skip_link else "Not detected",
        '<a href="#main-content" class="sr-only focus:not-sr-only">Skip to main content</a>', "html",
    ))

    has_search = bool(soup.find("input", attrs={"type": "search"}) or soup.find(attrs={"role": "search"}))
    items.append(_build_item(
        "site_search", "UX & Features", "Built-in Site Search",
        "present" if has_search else "missing",
        "High" if category in ("E-commerce", "Educational", "News", "Blog") else "Low",
        "Helps visitors jump straight to relevant content, products, or docs without friction.",
        "Add an accessible search landmark with an <input type=\"search\"> control.",
        "Present" if has_search else "Not detected on homepage",
        '<form role="search" action="/search">\n  <label for="site-search" class="sr-only">Search</label>\n  <input id="site-search" type="search" name="q" placeholder="Search…" />\n</form>',
        "html",
    ))

    has_privacy = any(k in text_lower for k in ("privacy policy", "privacy", "terms of service", "terms"))
    items.append(_build_item(
        "legal_links", "UX & Features", "Privacy & Terms Footer Links",
        "present" if has_privacy else "missing", "Medium",
        "Builds user credibility and supports GDPR/CCPA transparency expectations.",
        "Include clear Privacy Policy and Terms of Service links in your footer.",
        "Detected" if has_privacy else "Not detected",
        '<footer>\n  <a href="/privacy">Privacy Policy</a>\n  <a href="/terms">Terms of Service</a>\n</footer>',
        "html",
    ))

    has_contact = any(k in text_lower for k in ("contact", "support", "help center", "email"))
    items.append(_build_item(
        "contact_support", "UX & Features", "Clear Contact / Support Path",
        "present" if has_contact else "missing", "Medium",
        "Gives users an effortless way to reach your team, ask questions, or report issues.",
        "Add a visible Contact or Support link in your navigation bar or footer.",
        "Detected" if has_contact else "Not detected",
        '<a href="/contact">Contact Support</a>', "html",
    ))

    # Category-specific high-value suggestion
    if category in ("Blog", "News"):
        has_rss = bool(soup.find("link", attrs={"type": lambda t: t and ("rss" in t.lower() or "atom" in t.lower())}))
        items.append(_build_item(
            "rss_feed", "UX & Features", "RSS / Atom Syndication Feed",
            "present" if has_rss else "missing", "Medium",
            "Allows loyal readers and feed apps to subscribe to new articles automatically.",
            "Publish an /rss.xml feed and declare it inside <head>.",
            "Found" if has_rss else "Missing",
            '<link rel="alternate" type="application/rss+xml" title="RSS Feed" href="/rss.xml" />', "html",
        ))
    elif category == "SaaS":
        has_pricing = "pricing" in text_lower
        items.append(_build_item(
            "pricing_link", "UX & Features", "Transparent Pricing Navigation",
            "present" if has_pricing else "missing", "Medium",
            "SaaS buyers expect quick access to plan tiers and limits before signing up.",
            "Expose a clear Pricing link in your top navigation bar.",
            "Detected" if has_pricing else "Not detected on homepage",
            '<a href="/pricing">Pricing</a>', "html",
        ))
    elif category == "E-commerce":
        has_returns = any(k in text_lower for k in ("return", "refund", "shipping"))
        items.append(_build_item(
            "store_policies", "UX & Features", "Shipping & Return Policy Visibility",
            "present" if has_returns else "missing", "High",
            "Clear shipping and return terms reduce checkout hesitation and boost conversions.",
            "Surface concise shipping/return highlights near product CTAs and in the footer.",
            "Detected" if has_returns else "Not detected on homepage",
            '<p class="text-sm">Free 30-day returns &bull; Fast tracked shipping</p>', "html",
        ))

    # Compute deterministic readiness score
    total = len(items)
    present = sum(1 for i in items if i["status"] == "present")
    partial = sum(1 for i in items if i["status"] == "partial")
    missing = sum(1 for i in items if i["status"] == "missing")
    score = round(((present + 0.5 * partial) / total) * 100, 1) if total > 0 else None

    # Sort suggested additions by impact first
    impact_rank = {"High": 0, "Medium": 1, "Low": 2}
    recommended_next = sorted(
        [i for i in items if i["status"] != "present"],
        key=lambda x: impact_rank.get(x["impact"], 9),
    )

    return {
        "available": True,
        "score": score,
        "total_checks": total,
        "present_count": present,
        "partial_count": partial,
        "missing_count": missing,
        "headers_inspected": bool(headers),
        "groups": ["Compatibility", "Smoothness", "Security & Trust", "UX & Features"],
        "items": items,
        "top_additions": recommended_next[:8],
    }
