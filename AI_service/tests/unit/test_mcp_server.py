"""MCP server (spec 2026-11-18-agent-tools, step 3): the chat agent's tools for MCP clients, called in process."""

import json
from datetime import date

import pytest

pytest.importorskip("mcp")

from mcp.server.auth.middleware.auth_context import auth_context_var  # noqa: E402
from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser  # noqa: E402

from app.auth import create_internal_token  # noqa: E402
from app.config import Settings  # noqa: E402
from app.entrypoints.mcp_server import ERP_DENIED, InternalJwtVerifier, Services, build_server  # noqa: E402
from app.modules.tax_qa.workflows.agent_tools import TOOLS  # noqa: E402
from tests.unit.test_tax_qa_graph import retrieved  # noqa: E402

ARTICLE = "Điều 7. Giá tính thuế\nGiá tính thuế là giá bán chưa có thuế giá trị gia tăng."
SECRET = {"internal_jwt_secret": "x" * 40}


class Retrieval:
    def __init__(self, score=.9):
        self.calls, self.score = [], score

    async def hybrid_search(self, query, keywords, tax_types=None, on_date=None, **kwargs):
        self.calls.append(("search", query.split("\n")[0], tax_types, on_date))
        return [retrieved("k1", self.score), retrieved("k2", self.score - .1, path="Điều 4")]

    async def rerank(self, query, candidates, top_k=None):
        return candidates[:top_k]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        self.calls.append(("expand", [c.chunk_id for c in chunks], max_tokens))
        return chunks

    async def article_parts(self, number, path, on_date):
        self.calls.append(("article", number, path, on_date))
        return [retrieved("k7", 1.0, path="Điều 7", content=ARTICLE)] \
            if (number, path) == ("99/2099/TT-TEST", "Điều 7") else []

    async def documents_in_force(self, on_date):
        return [("99/2099/TT-TEST", "Thông tư mẫu", date(2026, 1, 1))]


class Calculator:
    async def rate_tiers(self, tax_year):
        return [{"rate": "0.15", "revenue_min_exclusive": None, "revenue_max": "3000000000", "not_for": []}]


class Erp:
    def __init__(self):
        self.scopes = []

    async def products(self, scope):
        self.scopes.append(scope)
        return [{"id": 9, "name": "Nước khoáng Lavie"}]

    async def period_figures(self, year, first_month, last_month):
        return {"year": year, "months": {"2026-01": {"sales": "1000"}}}


def server(**services):
    settings = Settings(_env_file=None, enable_jev=False, relevance_threshold=0.5, **services.pop("settings", {}))
    return build_server(Services(settings=settings, retrieval=services.pop("retrieval", Retrieval()), **services))


def text(result):
    blocks = result[0] if isinstance(result, tuple) else result
    return "\n".join(b.text for b in blocks)


async def names(srv):
    return [t.name for t in await srv.list_tools()]


async def test_the_law_tools_carry_the_chat_agent_descriptions_and_are_read_only():
    tools = {t.name: t for t in await server().list_tools()}
    assert set(tools) == {"search_law", "read_article"}
    for name in ("search_law", "read_article"):
        assert tools[name].description == TOOLS[name].description and tools[name].annotations.readOnlyHint
    assert set(tools["read_article"].inputSchema["required"]) == {"document_number", "article"}
    assert "clause" in tools["read_article"].inputSchema["properties"]


async def test_search_law_runs_the_chat_retrieve_lane_and_returns_numbered_passages():
    retrieval = Retrieval()
    out = text(await server(retrieval=retrieval).call_tool("search_law", {
        "query": "thuế suất xuất khẩu", "tax_type": "VAT", "on_date": "2026-11-18"}))
    assert retrieval.calls[0] == ("search", "thuế suất xuất khẩu", ["VAT"], date(2026, 11, 18))
    assert "[C1] 99/2099/TT-TEST — Điều 3" in out and "[Q1] " in out and "[C2]" in out


async def test_search_law_keeps_the_chat_relevance_gate():
    out = text(await server(retrieval=Retrieval(score=.3)).call_tool("search_law", {"query": "x"}))
    assert out == "Không tìm thấy đoạn nào đủ liên quan trong kho."


async def test_search_law_refuses_an_unknown_tax_code():
    retrieval = Retrieval()
    out = text(await server(retrieval=retrieval).call_tool("search_law", {"query": "x", "tax_type": "ABC"}))
    assert "tax_type phải là một trong" in out and retrieval.calls == []


async def test_read_article_reads_by_number_or_title_or_says_why_not():
    srv = server()
    found = text(await srv.call_tool("read_article", {"document_number": "Thông tư 99/2099/TT-TEST", "article": 7}))
    assert "Điều 7" in found and "Giá tính thuế là giá bán" in found
    by_title = text(await srv.call_tool("read_article", {"document_number": "Thông tư mẫu", "article": 7}))
    assert "Giá tính thuế là giá bán" in by_title
    missing = text(await srv.call_tool("read_article", {"document_number": "99/2099/TT-TEST", "article": 8}))
    assert missing.startswith("Kho không có Điều 8")


async def test_the_cit_rate_table_is_offered_with_a_calculator():
    srv = server(cit_calculator=Calculator())
    assert "cit_rate_tiers" in await names(srv)
    result = await srv.call_tool("cit_rate_tiers", {"tax_year": 2026})
    payload = result[1] if isinstance(result, tuple) else json.loads(text(result))
    assert "0.15" in json.dumps(payload)


async def test_erp_tools_need_both_a_reader_and_the_flag():
    assert "erp_find_products" not in await names(server(erp=Erp()))
    erp = Erp()
    srv = server(erp=erp, settings={"mcp_erp_tools_enabled": True})
    assert {"erp_find_products", "erp_period_figures"} <= set(await names(srv))
    await srv.call_tool("erp_find_products", {"text": "Nước khoáng Lavie", "limit": 50})
    assert erp.scopes[0]["limit"] == 20 and "lavie" in erp.scopes[0]["search_tokens"]


async def test_the_internal_jwt_is_verified_with_its_roles_as_scopes():
    settings = Settings(_env_file=None, **SECRET)
    verifier = InternalJwtVerifier(settings)
    token = await verifier.verify_token(create_internal_token(settings, "7", ["ACCOUNTANT"]))
    assert token.client_id == "7" and token.scopes == ["ACCOUNTANT"]
    assert await verifier.verify_token("not-a-token") is None
    other = Settings(_env_file=None, internal_jwt_secret="y" * 40)
    assert await verifier.verify_token(create_internal_token(other, "7", ["OWNER"])) is None


@pytest.mark.parametrize("roles,denied", [(["SALES_STAFF"], True), (["ACCOUNTANT"], False)])
async def test_over_http_the_erp_figures_follow_the_revenue_roles(roles, denied):
    settings = Settings(_env_file=None, **SECRET)
    token = await InternalJwtVerifier(settings).verify_token(create_internal_token(settings, "7", roles))
    srv = server(erp=Erp(), settings={"mcp_erp_tools_enabled": True, **SECRET})
    reset = auth_context_var.set(AuthenticatedUser(token))
    try:
        out = text(await srv.call_tool("erp_period_figures", {"year": 2026, "first_month": 1, "last_month": 3}))
    finally:
        auth_context_var.reset(reset)
    assert (out == ERP_DENIED) is denied


async def test_the_http_server_requires_a_bearer_token():
    settings = Settings(_env_file=None, enable_jev=False, **SECRET)
    srv = build_server(Services(settings=settings, retrieval=Retrieval()), http=True, port=8099)
    from starlette.testclient import TestClient

    with TestClient(srv.streamable_http_app()) as client:
        assert client.post("/mcp", json={}).status_code == 401


async def test_the_answer_prompt_points_to_the_tools():
    prompt = await server().get_prompt("hoi_dap_thue", {"question": "Thuế suất nước khoáng?"})
    body = prompt.messages[0].content.text
    assert "Thuế suất nước khoáng?" in body and "search_law" in body and "read_article" in body
