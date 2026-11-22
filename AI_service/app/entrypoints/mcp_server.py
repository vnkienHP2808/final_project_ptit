"""MCP server (spec 2026-11-18-agent-tools, step 3): the tax agent's tools for MCP clients (Claude Desktop, MCP
Inspector). The law tools are the chat agent's own: same descriptions, same retrieve node (relevance gate, JEV or local
ranking) and same article reader (agent_tools, law_tools). The CIT rate table is the calculator's rule store. ERP
figures are read-only, off unless MCP_ERP_TOOLS_ENABLED, and over HTTP only for the roles that may see revenue.

Run (needs the `mcp` extra and the dev database):
  stdio, for a local client:         uv run --no-sync python -m app.entrypoints.mcp_server
  HTTP, internal JWT required:       uv run --no-sync python -m app.entrypoints.mcp_server --http [--port 8002]
On stdio, stdout is the protocol channel: nothing here prints to it, logs go to stderr.
"""

import argparse
import logging
import sys
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from app.auth import decode_internal_token
from app.config import Settings, get_settings, service_principals_allowed
from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.cit_calculation import may_view_revenue
from app.modules.tax_qa.domain.product_resolution import search_scope
from app.modules.tax_qa.workflows.agent_answer import numbered, passage_entry
from app.modules.tax_qa.workflows.agent_tools import TOOLS, ReadArticle, SearchLaw
from app.modules.tax_qa.workflows.law_tools import article_passages, search_seeds
from app.modules.tax_qa.workflows.nodes import retrieval as retrieval_nodes
from app.modules.tax_qa.workflows.nodes.common import format_context
from app.shared.errors import Unauthorized
from app.tax_codes import ALL_CODES

log = logging.getLogger(__name__)
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
INSTRUCTIONS = ("Công cụ tra cứu pháp luật thuế Việt Nam (kho văn bản còn hiệu lực của SmallBiz Manager) và dữ liệu "
                "doanh nghiệp. Đoạn luật trả về được đánh số [C#][Q#]: khi trả lời người dùng, dẫn đúng câu nguồn và "
                "không suy ra mức, tỉ lệ, thời hạn không có trong câu được trích.")
OnDate = Annotated[str | None, Field(description="Ngày áp dụng YYYY-MM-DD; bỏ trống là hôm nay.")]
ERP_DENIED = "Tài khoản này không có quyền xem số liệu kinh doanh (chỉ OWNER, ADMIN, ACCOUNTANT)."
DEFAULT_PORT = 8002


@dataclass
class Services:
    settings: Settings
    retrieval: Any  # the chat's retrieval port (wrapped for JEV when the chat uses JEV)
    cit_calculator: Any = None
    erp: Any = None  # ERPDataTool: products() and period_figures(); None keeps the ERP tools off
    warmup: Callable[[], Awaitable[Any]] | None = None  # loads the local models before the first call


class InternalJwtVerifier:
    """The platform's internal JWT (HS256, the API's own check): its roles become the token's scopes."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            principal = decode_internal_token(token, self.settings)
        except Unauthorized:
            return None
        if not principal.is_user and not service_principals_allowed(self.settings):
            return None
        return AccessToken(token=token, client_id=principal.user_id, scopes=list(principal.roles),
                           subject=principal.user_id)


def may_read_erp() -> bool:
    """stdio has no token: the local operator runs the server under their own account. Over HTTP, the roles of the
    token decide, as for the chat's revenue (spec 2026-11-15 §5)."""
    token = get_access_token()
    return token is None or may_view_revenue(token.scopes)


def day(on_date: str | None) -> date:
    return date.fromisoformat(on_date) if on_date else date.today()


def passages_text(passages: list, empty: str) -> str:
    entries = [passage_entry(f"C{i}", p) for i, p in enumerate(passages, 1)]
    return format_context(numbered(entries)) if entries else empty


def build_server(services: Services, *, http: bool = False, port: int = DEFAULT_PORT) -> FastMCP:
    settings = services.settings
    retrieve = retrieval_nodes.make_nodes(
        TaxQADeps(gateway=None, retrieval=services.retrieval, settings=settings), None)["retrieve"]

    @asynccontextmanager
    async def lifespan(_server):
        if services.warmup is not None:
            try:
                await services.warmup()
            except Exception as exc:  # noqa: BLE001 - a failed warmup only makes the first call slower
                log.warning("MCP warmup failed: %s", type(exc).__name__)
        yield {}

    auth = {}
    if http:
        base = f"http://127.0.0.1:{port}"
        auth = {"token_verifier": InternalJwtVerifier(settings),
                # the internal JWT names no audience; the verifier checks its issuer and signature instead
                "auth": AuthSettings(issuer_url=base, resource_server_url=f"{base}/mcp",
                                     validate_token_resource=False)}
    server = FastMCP("smallbiz-tax", instructions=INSTRUCTIONS, lifespan=lifespan, host="127.0.0.1", port=port, **auth)
    search_fields, read_fields = SearchLaw.model_fields, ReadArticle.model_fields

    @server.tool(name="search_law", description=TOOLS["search_law"].description, annotations=READ_ONLY)
    async def search_law(query: Annotated[str, Field(description=search_fields["query"].description)],
                         tax_type: Annotated[str | None, Field(
                             description=search_fields["tax_type"].description + " Một trong: "
                             + ", ".join(ALL_CODES))] = None,
                         on_date: OnDate = None) -> str:
        if tax_type is not None and tax_type not in ALL_CODES:
            return f"tax_type phải là một trong: {', '.join(ALL_CODES)}."
        state = {"question": query, "on_date": day(on_date), "source_type": "legal", "company_context": {}}
        passages, _, _ = await search_seeds(retrieve, services.retrieval, state, query, set(),
                                            [SearchLaw(query=query, tax_type=tax_type)],
                                            settings.max_context_tokens, settings.rerank_top_k)
        return passages_text(passages, "Không tìm thấy đoạn nào đủ liên quan trong kho.")

    @server.tool(name="read_article", description=TOOLS["read_article"].description, annotations=READ_ONLY)
    async def read_article(document_number: Annotated[str, Field(
                               description=read_fields["document_number"].description)],
                           article: Annotated[int, Field(description=read_fields["article"].description)],
                           clause: Annotated[int | None, Field(description=read_fields["clause"].description)] = None,
                           on_date: OnDate = None) -> str:
        passages, why = await article_passages(
            services.retrieval, document_number, article, clause, day(on_date),
            settings.max_context_tokens + settings.tax_qa_agent_extra_context_tokens)
        return (why + "\n\n" if passages and why else "") + passages_text(passages, why)

    if services.cit_calculator is not None:
        @server.tool(name="cit_rate_tiers", annotations=READ_ONLY, description=(
            "Các mức thuế suất thuế TNDN áp dụng cho kỳ tính thuế, theo doanh thu năm trước liền kề, từ bảng quy tắc "
            "đã duyệt của máy tính thuế: rate, revenue_min_exclusive, revenue_max (đồng), not_for (đối tượng loại "
            "trừ)."))
        async def cit_rate_tiers(tax_year: Annotated[int, Field(description="Năm tính thuế, vd 2026.")]) -> list[dict]:
            return await services.cit_calculator.rate_tiers(tax_year)

    if services.erp is not None and settings.mcp_erp_tools_enabled:
        @server.tool(name="erp_find_products", annotations=READ_ONLY, description=(
            "Tìm sản phẩm trong ERP của doanh nghiệp theo tên hoặc mã (chỉ đọc): tên, danh mục, thuế suất GTGT đang "
            "khai, các biến thể."))
        async def erp_find_products(text: Annotated[str, Field(description="Tên hoặc mã sản phẩm.")],
                                    limit: Annotated[int, Field(description="Số dòng tối đa, 1–20.")] = 10
                                    ) -> list[dict] | str:
            if not may_read_erp():
                return ERP_DENIED
            return await services.erp.products({**search_scope(text), "limit": max(1, min(limit, 20))})

        @server.tool(name="erp_period_figures", annotations=READ_ONLY, description=(
            "Số liệu theo tháng của doanh nghiệp trong ERP (chỉ đọc): doanh thu bán hàng, mua vào, giá vốn, tiền "
            "lương; dùng cho tạm tính thuế GTGT, TNCN theo kỳ."))
        async def erp_period_figures(year: Annotated[int, Field(description="Năm, vd 2026.")],
                                     first_month: Annotated[int, Field(description="Tháng đầu, 1–12.")],
                                     last_month: Annotated[int, Field(description="Tháng cuối, 1–12.")]) -> dict | str:
            if not may_read_erp():
                return ERP_DENIED
            return await services.erp.period_figures(year, first_month, last_month)

    @server.prompt(name="hoi_dap_thue", description="Trả lời câu hỏi thuế chỉ từ kho văn bản, có dẫn nguồn.")
    def hoi_dap_thue(question: str) -> str:
        return (f"Câu hỏi: {question}\n\nDùng search_law để tìm quy định liên quan và read_article khi đoạn tìm được "
                "dẫn chiếu tới một Điều khác. Trả lời từng ý kèm [C#][Q#] của câu nguồn; điều kho không có thì nói rõ "
                "là chưa có nguồn.")

    return server


def real_services() -> Services:
    """The chat's own services (app.bootstrap): retrieval wrapped for JEV exactly as the chat graph does."""
    from app.bootstrap import get_cit_calculator, get_embedding_service, get_jev_guard, get_retrieval_service
    from app.infrastructure.erp.reader import ERPDataTool

    settings = get_settings()
    retrieval = get_retrieval_service()
    if settings.enable_jev and (guard := get_jev_guard()) is not None:
        from app.modules.tax_qa.workflows.nodes.jev import JevRetrieval

        retrieval = JevRetrieval(retrieval, guard, settings, None)
    erp = ERPDataTool() if settings.erp_read_database_url and settings.mcp_erp_tools_enabled else None
    warmup = get_embedding_service().warmup if settings.embedding_provider == "local" else None
    return Services(settings=settings, retrieval=retrieval, cit_calculator=get_cit_calculator(), erp=erp,
                    warmup=warmup)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="SmallBiz tax MCP server")
    parser.add_argument("--http", action="store_true", help="streamable HTTP on 127.0.0.1 with the internal JWT")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    server = build_server(real_services(), http=args.http, port=args.port)
    server.run("streamable-http" if args.http else "stdio")


if __name__ == "__main__":
    main()
