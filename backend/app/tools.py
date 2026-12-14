import httpx
from bs4 import BeautifulSoup

MAX_CHARS = 4000  # 只取前 4000 字，控制 token 用量


async def fetch_url(url: str) -> str:
    """下载网页，返回纯文本（最多 MAX_CHARS 字）。"""
    if not url.startswith(("http://", "https://")):
        raise ValueError("url 必须以 http:// 或 https:// 开头")
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as http:
        resp = await http.get(url, headers={"User-Agent": "agent-task-runner/0.1"})
        resp.raise_for_status()
    text = BeautifulSoup(resp.text, "html.parser").get_text(" ", strip=True)
    return text[:MAX_CHARS]
