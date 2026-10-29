"""Compatibility import; implementation lives in app.infrastructure.llm.reranker."""

from app._compat import redirect

redirect(__name__, "app.infrastructure.llm.reranker")
