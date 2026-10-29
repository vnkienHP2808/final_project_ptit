"""Compatibility import; implementation lives in app.infrastructure.llm.embedding."""

from app._compat import redirect

redirect(__name__, "app.infrastructure.llm.embedding")
