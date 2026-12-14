import asyncio
import ipaddress
import re
import socket
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

MAX_CHARS = 4000  # 只取前 4000 字，控制 token 用量
MAX_BYTES = 2_000_000  # 最多下载 2MB，防止巨型页面吃满内存
ALLOWED_CONTENT_TYPES = ("text/html", "text/plain", "application/xhtml+xml")


def _check_host(parsed) -> None:
    """只允许公网主机：解析域名并拒绝回环 / 内网 / 链路本地地址（防 SSRF）。
    注意：这里解析一次再交给 httpx 再解析一次，彻底防 DNS rebinding 需要自定义
    transport；作为练习项目先挡住直接的 http://127.0.0.1 这类请求。"""
    host = parsed.hostname
    if not host:
        raise ValueError("url 缺少主机名")
    try:
        infos = socket.getaddrinfo(host, parsed.port or 80, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise ValueError(f"域名解析失败：{host}") from exc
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
            raise ValueError(f"不允许访问内网或本机地址：{host}")


def html_to_text(html: str) -> str:
    """HTML -> 纯文本：去掉 script/style/noscript（省 token），合并空白。"""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
    return text[:MAX_CHARS]


async def fetch_url(url: str) -> str:
    """下载网页，返回纯文本（最多 MAX_CHARS 字）。"""
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("url 必须以 http:// 或 https:// 开头")
    await asyncio.to_thread(_check_host, parsed)

    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as http:
        async with http.stream("GET", url, headers={"User-Agent": "agent-task-runner/0.1"}) as resp:
            resp.raise_for_status()
            # 重定向后的目标也要检查
            await asyncio.to_thread(_check_host, urlparse(str(resp.url)))
            ctype = resp.headers.get("content-type", "").split(";")[0].strip().lower()
            if ctype and ctype not in ALLOWED_CONTENT_TYPES:
                raise ValueError(f"不支持的内容类型：{ctype}")
            chunks: list[bytes] = []
            size = 0
            async for chunk in resp.aiter_bytes():
                size += len(chunk)
                if size > MAX_BYTES:
                    break  # 截断，前面的正文已经够了
                chunks.append(chunk)
            body = b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
    return html_to_text(body)
