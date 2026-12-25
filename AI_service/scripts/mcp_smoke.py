"""Smoke test of the MCP server over real stdio (spec 2026-11-18-agent-tools): start it as an MCP client would, list
its tools, then call search_law and read_article on the dev database. search_law ranks as the chat does (with JEV on,
one small model call per search).

usage: uv run --no-sync python scripts/mcp_smoke.py ["query"] [document_number article]
"""

import asyncio
import os
import sys
import time
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(query: str, document: str, article: int) -> None:
    # the client passes only a minimal environment by default: keep HF_HUB_OFFLINE and the rest of this shell's
    params = StdioServerParameters(command=sys.executable, args=["-m", "app.entrypoints.mcp_server"],
                                   env=dict(os.environ))
    async with stdio_client(params) as (read, write), ClientSession(
            read, write, read_timeout_seconds=timedelta(seconds=180)) as session:  # first call loads the models
        info = await session.initialize()
        print("server:", info.serverInfo.name)
        tools = await session.list_tools()
        print("tools:", [t.name for t in tools.tools])
        prompts = await session.list_prompts()
        print("prompts:", [p.name for p in prompts.prompts])
        for name, arguments in (("search_law", {"query": query}), ("search_law", {"query": query}),
                                ("read_article", {"document_number": document, "article": article})):
            started = time.perf_counter()
            result = await session.call_tool(name, arguments)
            seconds = time.perf_counter() - started
            text = "\n".join(getattr(block, "text", "") for block in result.content)
            print(f"\n== {name} {arguments} {seconds:.1f} s error={result.isError}\n{text[:1200]}")


if __name__ == "__main__":
    args = sys.argv[1:]
    asyncio.run(main(args[0] if args else "thuế suất thuế GTGT nước uống đóng chai",
                     args[1] if len(args) > 1 else "114/VBHN-VPQH", int(args[2]) if len(args) > 2 else 9))
