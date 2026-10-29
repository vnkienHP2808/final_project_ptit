"""Compatibility import; implementation lives in app.infrastructure.llm.gateway."""

from app._compat import redirect

redirect(__name__, "app.infrastructure.llm.gateway")
