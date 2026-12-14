import asyncio
import ipaddress
import re
import socket
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

MAX_CHARS = 2500  # only keep the first 2500 characters to control token usage
MAX_BYTES = 2_000_000  # download at most 2MB so huge pages cannot exhaust memory
ALLOWED_CONTENT_TYPES = ("text/html", "text/plain", "application/xhtml+xml")


def _check_host(parsed) -> None:
    """Allow public hosts only: resolve the name and reject loopback / private / link-local
    addresses (SSRF guard). Note: we resolve once here and httpx resolves again; fully
    preventing DNS rebinding needs a custom transport. As a practice project this blocks
    the obvious http://127.0.0.1 style requests."""
    host = parsed.hostname
    if not host:
        raise ValueError("url is missing a hostname")
    try:
        infos = socket.getaddrinfo(host, parsed.port or 80, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise ValueError(f"DNS lookup failed: {host}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise ValueError(f"Refusing to fetch a private or loopback address: {host}")


def html_to_text(html: str) -> str:
    """HTML -> plain text: drop script/style/noscript (saves tokens), collapse whitespace."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
    return text[:MAX_CHARS]


async def fetch_url(url: str) -> str:
    """Download a web page and return its plain text (at most MAX_CHARS characters)."""
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("url must start with http:// or https://")
    await asyncio.to_thread(_check_host, parsed)

    async with (
        httpx.AsyncClient(timeout=10, follow_redirects=True) as http,
        http.stream("GET", url, headers={"User-Agent": "agent-task-runner/0.1"}) as resp,
    ):
        resp.raise_for_status()
        # the redirect target must pass the same check
        await asyncio.to_thread(_check_host, urlparse(str(resp.url)))
        ctype = resp.headers.get("content-type", "").split(";")[0].strip().lower()
        if ctype and ctype not in ALLOWED_CONTENT_TYPES:
            raise ValueError(f"Unsupported content type: {ctype}")
        chunks: list[bytes] = []
        size = 0
        async for chunk in resp.aiter_bytes():
            size += len(chunk)
            if size > MAX_BYTES:
                break  # truncate: the leading body is enough
            chunks.append(chunk)
        body = b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
    return html_to_text(body)
