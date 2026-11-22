"""Tavily search API (spec 2026-11-20-web-search §4.1): POST /search with the allowed domains as include_domains, basic
depth (1 credit). The caller filters the hosts again: the provider's filter is never trusted alone."""

import httpx

from app.modules.tax_qa.application.ports import WebHit
from app.shared.errors import WebSearchError


class TavilySearch:
    def __init__(self, api_key: str, base_url: str = "https://api.tavily.com",
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._key, self._base_url, self._transport = api_key, base_url.rstrip("/"), transport

    async def search(self, query: str, domains: list[str], limit: int, timeout_s: float) -> list[WebHit]:
        body = {"query": query, "search_depth": "basic", "topic": "general", "max_results": limit,
                "include_domains": list(domains), "include_answer": False, "include_raw_content": False}
        try:
            async with httpx.AsyncClient(timeout=timeout_s, transport=self._transport) as client:
                reply = await client.post(f"{self._base_url}/search", json=body,
                                          headers={"Authorization": f"Bearer {self._key}"})
                reply.raise_for_status()
                results = reply.json().get("results")
        except (httpx.HTTPError, ValueError) as exc:  # status, network, timeout; ValueError: body is not JSON
            raise WebSearchError(f"web search failed: {type(exc).__name__}") from exc
        if not isinstance(results, list):
            raise WebSearchError("web search answered without results")
        return [WebHit(str(r.get("title") or ""), str(r.get("url") or ""), str(r.get("content") or ""))
                for r in results if isinstance(r, dict) and r.get("url")]
