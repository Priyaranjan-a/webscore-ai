"""URL validation and SSRF protection utilities."""

from __future__ import annotations

import ipaddress
import re
import socket
from typing import Iterable, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, urlunparse

import httpx

MAX_URL_LENGTH = 2048

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata",
    "ip6-localhost",
    "ip6-loopback",
}

BLOCKED_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".home.arpa",
)

# Cloud metadata & special-use IP networks beyond standard ipaddress flags
EXTRA_BLOCKED_NETWORKS = (
    ipaddress.ip_network("100.64.0.0/10"),   # CGNAT
    ipaddress.ip_network("169.254.0.0/16"),  # Link-local / cloud metadata
    ipaddress.ip_network("192.0.0.0/24"),    # IETF protocol assignments
    ipaddress.ip_network("192.0.2.0/24"),    # TEST-NET-1
    ipaddress.ip_network("198.18.0.0/15"),   # Benchmarking
    ipaddress.ip_network("198.51.100.0/24"), # TEST-NET-2
    ipaddress.ip_network("203.0.113.0/24"),  # TEST-NET-3
    ipaddress.ip_network("240.0.0.0/4"),     # Reserved
)


class URLValidationError(ValueError):
    """Raised when a URL fails syntax or SSRF validation."""


NAT64_WELL_KNOWN_PREFIX = ipaddress.ip_network("64:ff9b::/96")


def is_ip_blocked(ip_str: str) -> bool:
    """Return True if the IP address is private, loopback, link-local, multicast, or reserved."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True

    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif ip in NAT64_WELL_KNOWN_PREFIX:
            # Unwrap RFC 6052 DNS64/NAT64 synthesized address and validate the embedded IPv4
            embedded_ipv4 = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
            return is_ip_blocked(str(embedded_ipv4))

    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return True

    if isinstance(ip, ipaddress.IPv4Address):
        for net in EXTRA_BLOCKED_NETWORKS:
            if ip in net:
                return True

    return False


def normalize_url(raw_url: str) -> str:
    """Normalize user-submitted URL string and perform syntax validation."""
    if not raw_url or not isinstance(raw_url, str):
        raise URLValidationError("Please enter a website URL.")

    candidate = raw_url.strip()
    if len(candidate) > MAX_URL_LENGTH:
        raise URLValidationError(f"URL exceeds maximum length of {MAX_URL_LENGTH} characters.")

    if re.search(r"[\s\x00-\x1f\x7f]", candidate):
        raise URLValidationError("URL must not contain spaces or control characters.")

    # Auto-prepend https:// if user omitted scheme (e.g., "example.com")
    if "://" not in candidate:
        if candidate.startswith("//"):
            candidate = "https:" + candidate
        else:
            candidate = "https://" + candidate

    parsed = urlparse(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise URLValidationError("Only http:// and https:// URLs are supported.")

    if parsed.username or parsed.password:
        raise URLValidationError("URLs containing embedded credentials are not allowed.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise URLValidationError("URL is missing a valid hostname.")

    if hostname in BLOCKED_HOSTNAMES or any(hostname.endswith(s) for s in BLOCKED_SUFFIXES):
        raise URLValidationError("Scanning local or internal hostnames is not permitted.")

    # Must look like either an IP literal or a hostname with a dot (public domain)
    try:
        ipaddress.ip_address(hostname)
        is_literal_ip = True
    except ValueError:
        is_literal_ip = False

    if is_literal_ip:
        if is_ip_blocked(hostname):
            raise URLValidationError("Scanning private, loopback, or reserved IP addresses is blocked.")
    else:
        if "." not in hostname or hostname.startswith(".") or ".." in hostname:
            raise URLValidationError("Please enter a valid public domain name (e.g., https://example.com).")
        if not re.match(r"^[a-z0-9.-]+$", hostname):
            raise URLValidationError("Hostname contains invalid characters.")

    if parsed.port is not None and parsed.port not in (80, 443, 8080, 8443):
        raise URLValidationError("Only standard web ports (80, 443, 8080, 8443) are allowed.")

    netloc = hostname
    if parsed.port is not None:
        if not ((scheme == "http" and parsed.port == 80) or (scheme == "https" and parsed.port == 443)):
            netloc = f"{hostname}:{parsed.port}"

    path = parsed.path or "/"
    normalized = urlunparse((scheme, netloc, path, parsed.params, parsed.query, ""))
    return normalized


def resolve_and_validate_host(hostname: str, port: int = 443) -> List[str]:
    """Resolve hostname via DNS and verify EVERY resolved IP is publicly routable."""
    clean_host = hostname.strip().lower().rstrip(".")
    if not clean_host:
        raise URLValidationError("Empty hostname.")

    if clean_host in BLOCKED_HOSTNAMES or any(clean_host.endswith(s) for s in BLOCKED_SUFFIXES):
        raise URLValidationError(f"Blocked internal hostname: {clean_host}")

    try:
        literal = ipaddress.ip_address(clean_host)
        if is_ip_blocked(str(literal)):
            raise URLValidationError(f"Blocked IP address: {clean_host}")
        return [str(literal)]
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(clean_host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise URLValidationError(f"Could not resolve hostname '{clean_host}': {exc}") from exc

    ips: List[str] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = sockaddr[0]
        if is_ip_blocked(ip_str):
            raise URLValidationError(
                f"Hostname '{clean_host}' resolves to a restricted/private IP address and is blocked."
            )
        if ip_str not in ips:
            ips.append(ip_str)

    if not ips:
        raise URLValidationError(f"No IP addresses resolved for '{clean_host}'.")
    return ips


def validate_public_url(raw_url: str) -> Tuple[str, str, List[str]]:
    """Full validation: syntax + DNS resolution SSRF check.

    Returns (normalized_url, hostname, resolved_ips).
    """
    normalized = normalize_url(raw_url)
    parsed = urlparse(normalized)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    hostname = parsed.hostname or ""
    ips = resolve_and_validate_host(hostname, port)
    return normalized, hostname, ips


def is_url_safe_for_browser(url: str) -> bool:
    """Fast check for Playwright route interception."""
    try:
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        if scheme in ("data", "blob", "about"):
            return True
        if scheme not in ("http", "https"):
            return False
        hostname = (parsed.hostname or "").strip().lower().rstrip(".")
        if not hostname:
            return False
        if hostname in BLOCKED_HOSTNAMES or any(hostname.endswith(s) for s in BLOCKED_SUFFIXES):
            return False
        port = parsed.port or (443 if scheme == "https" else 80)
        resolve_and_validate_host(hostname, port)
        return True
    except URLValidationError:
        return False
    except Exception:
        return False


async def safe_http_get(
    url: str,
    timeout: float = 12.0,
    max_redirects: int = 5,
    headers: Optional[dict] = None,
    max_bytes: int = 3_000_000,
) -> httpx.Response:
    """Perform an HTTP GET that validates every hop against SSRF rules."""
    current_url = url
    req_headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; WebScoreAI/1.0; +https://webscore.ai/bot)"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    if headers:
        req_headers.update(headers)

    async with httpx.AsyncClient(
        follow_redirects=False,
        timeout=httpx.Timeout(timeout, connect=8.0),
        verify=True,
    ) as client:
        for _ in range(max_redirects + 1):
            normalized, _, _ = validate_public_url(current_url)
            response = await client.get(normalized, headers=req_headers)
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("location")
                if not location:
                    return response
                next_url = urljoin(normalized, location)
                validate_public_url(next_url)
                current_url = next_url
                continue
            if len(response.content) > max_bytes:
                raise URLValidationError("Target response exceeded maximum allowed size.")
            return response

    raise URLValidationError("Too many redirects while connecting to target website.")


def filter_same_origin_links(base_url: str, links: Iterable[str], limit: int = 20) -> List[str]:
    """Deduplicate and filter candidate links to safe public http(s) URLs."""
    base_host = (urlparse(base_url).hostname or "").lower()
    seen = set()
    selected: List[str] = []
    for raw in links:
        if not raw or raw.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        absolute = urljoin(base_url, raw.strip())
        parsed = urlparse(absolute)
        if parsed.scheme.lower() not in ("http", "https"):
            continue
        host = (parsed.hostname or "").lower()
        if not host or host in BLOCKED_HOSTNAMES:
            continue
        # Prioritize same-origin links to keep link checks fast and relevant
        if host != base_host:
            continue
        clean = urlunparse((parsed.scheme, parsed.netloc, parsed.path or "/", "", parsed.query, ""))
        if clean not in seen and clean != base_url:
            seen.add(clean)
            selected.append(clean)
        if len(selected) >= limit:
            break
    return selected
