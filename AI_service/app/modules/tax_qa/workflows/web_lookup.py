"""Web search shared by the agent's search_web and the "Tìm thêm trên web" button (23/11).

The button: no rule told a whole missing document from a missing detail well enough to open the web by itself (the
model naming documents opened it on 7–10/20 turns the corpus answered, the vbpl catalog caught 7/96 hidden documents,
docs/verification/CATALOG_20261123), so under an answer with a "Nguồn trong kho chưa có" line the user decides. A cheap
call writes the query from the question and the missing part; code searches the allowed domains; the results are
references beside the answer, never sources, and the documents the corpus lacks become corpus suggestions."""

import asyncio
import logging
import time
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.workflows.agent_tools import SearchWeb
from app.modules.tax_qa.workflows.web_tools import (
    WEB_FAILED,
    format_web,
    screen_query,
    suggestions,
    web_entries,
    web_sources,
    with_corpus,
)
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError, RetrievalError, WebSearchError
from app.shared.tracing import TraceContext

log = logging.getLogger(__name__)

QUERY_CHARS = 300  # the fallback query: the missing part, then the question


async def search_web(deps: TaxQADeps, args: SearchWeb, found: list[dict], identities: list[str]) -> tuple[dict, str]:
    """search_web: the allowed domains only, the hosts checked again by code; the results join `found` with whether
    the corpus holds each document they name, and the missing ones become corpus suggestions. Returns the log entry
    and the text for the model."""
    settings = deps.settings
    entry: dict[str, Any] = {"tool": "search_web", "args": args.model_dump()}
    if why := screen_query(args.query, identities):
        return {**entry, "refused": "company_data"}, why
    step = time.perf_counter()
    try:
        hits = await deps.web_search.search(args.query, list(settings.web_search_domains),
                                            settings.web_search_max_results, settings.web_search_timeout_s)
    except WebSearchError as exc:
        return {**entry, "error": str(exc)}, WEB_FAILED
    entries, dropped = web_entries(hits, len(found) + 1, settings.web_search_domains,
                                   settings.web_search_secondary_domains, settings.web_search_snippet_chars,
                                   seen_urls=[e["url"] for e in found])
    numbers = {n for e in entries for n in e["documents"]}
    lookup = getattr(deps.retrieval, "known_documents", None)
    try:
        known = await lookup(numbers) if lookup and numbers else set()
    except (RetrievalError, OSError):
        known = None  # unknown: nothing is suggested rather than a document the corpus may hold
    entries = with_corpus(entries, known)
    found += entries
    if deps.corpus_suggestions is not None and (rows := suggestions(entries)):
        try:
            await deps.corpus_suggestions.record(rows)
        except Exception:  # best effort: a failed write never costs the answer
            log.warning("corpus suggestion write failed", exc_info=True)
    return {**entry, "kept": len(entries), "dropped_domain": dropped,
            "seconds": round(time.perf_counter() - step, 1)}, format_web(entries)


class WebQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    query: str = Field(description=SearchWeb.model_fields["query"].description)


def missing_documents(found: list[dict]) -> list[str]:
    return sorted({d["number"] for e in found for d in e["documents"] if d["in_corpus"] is False})


class WebLookup:
    """The search behind the button, for an answer already given."""

    def __init__(self, deps: TaxQADeps) -> None:
        self.deps = deps

    @property
    def ready(self) -> bool:
        s = self.deps.settings
        return bool(s.tax_qa_web_search_on_request and self.deps.web_search is not None and s.web_search_domains
                    and s.tavily_api_key)

    async def search(self, question: str, missing: list[str], identities: list[str],
                     trace: TraceContext | None = None) -> dict:
        settings = self.deps.settings
        query, source = ("; ".join(missing) or question)[:QUERY_CHARS], "missing"
        system, user = render_prompt("web_lookup_query", settings.tax_qa_web_lookup_prompt_version,
                                     question=question, missing="; ".join(missing))
        try:
            written = await asyncio.wait_for(self.deps.gateway.structured_completion(
                "summary", system, user, WebQuery, trace=trace, node_name="web_lookup_query",
                prompt_version=settings.tax_qa_web_lookup_prompt_version), timeout=settings.web_search_timeout_s * 2)
            if written.query.strip():
                query, source = written.query.strip()[:QUERY_CHARS], "model"
        except (LLMError, ValidationError, TimeoutError):
            pass  # the missing part itself is still a query about the law
        found: list[dict] = []
        entry, _ = await search_web(self.deps, SearchWeb(query=query), found, identities)
        return {"query": query, "query_from": source, "web_sources": web_sources(found),
                "missing_documents": missing_documents(found),
                **({"failed": "company_data" if entry.get("refused") else "provider"}
                   if entry.get("refused") or entry.get("error") else {})}
