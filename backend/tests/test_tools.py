"""fetch_url 的安全与文本清洗（全部离线，不真的联网）。"""

import asyncio
import socket

import pytest

from app import tools
from app.tools import fetch_url, html_to_text


def test_html_to_text_drops_script_and_style_and_collapses_whitespace():
    html = """<html><head><style>.a{color:red}</style></head><body>
    <script>var x = 1; /* lots of js noise */</script>
    <noscript>enable js</noscript>
    <h1>Hello</h1>
    <p>Real   content
       here.</p>
    </body></html>"""
    assert html_to_text(html) == "Hello Real content here."


def test_html_to_text_truncates_to_max_chars():
    assert len(html_to_text("<p>" + "a" * 10_000 + "</p>")) == tools.MAX_CHARS


def test_rejects_non_http_scheme():
    with pytest.raises(ValueError, match="http"):
        asyncio.run(fetch_url("file:///etc/passwd"))


def test_rejects_loopback_and_private_targets():
    for url in (
        "http://127.0.0.1:8000/health",
        "http://[::1]:8000/",
        "http://10.0.0.5/",
        "http://169.254.169.254/latest/meta-data/",
    ):
        with pytest.raises(ValueError, match="内网|本机"):
            asyncio.run(fetch_url(url))


def test_rejects_public_name_that_resolves_to_private_ip(monkeypatch):
    # 模拟 DNS 把 evil.example 解析到内网地址 10.0.0.1
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.1", 80))],
    )
    with pytest.raises(ValueError, match="内网|本机"):
        asyncio.run(fetch_url("http://evil.example/"))
