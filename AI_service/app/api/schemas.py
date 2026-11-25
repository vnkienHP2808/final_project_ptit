"""Compatibility import; implementation lives in app.entrypoints.schemas."""

from app._compat import redirect

redirect(__name__, "app.entrypoints.schemas")
