"""Authorised web search. Only the configured search API is contacted; result pages are never fetched."""
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings


class SearchUnavailable(RuntimeError):
    pass


def configured() -> bool:
    s = get_settings()
    return (s.search_provider == "tavily" and bool(s.search_api_key)) or (
        s.search_provider == "searxng" and bool(s.search_url))


def _allowed(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    domains = [d.strip().lower() for d in get_settings().search_allowed_domains.split(",") if d.strip()]
    return parsed.scheme == "https" and (not domains or any(host == d or host.endswith("." + d) for d in domains))


def search(query: str, limit: int = 5, transport: httpx.BaseTransport | None = None) -> list[dict]:
    s = get_settings()
    if not configured():
        raise SearchUnavailable("No search provider is configured")
    try:
        with httpx.Client(timeout=20, transport=transport) as client:
            if s.search_provider == "tavily":
                r = client.post("https://api.tavily.com/search", headers={"Authorization": f"Bearer {s.search_api_key}"},
                                json={"query": query, "max_results": limit})
            else:
                r = client.get(s.search_url.rstrip("/") + "/search", params={"q": query, "format": "json"})
            r.raise_for_status()
            results = r.json()["results"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise SearchUnavailable(f"Search failed ({type(exc).__name__})")
    return [{"url": x["url"], "title": str(x.get("title", ""))[:200], "text": str(x.get("content", ""))[:1200]}
            for x in results if _allowed(x.get("url", ""))][:limit]
