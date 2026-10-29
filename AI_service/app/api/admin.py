"""Compatibility import; implementation lives in app.entrypoints.admin."""

from app._compat import redirect

redirect(__name__, "app.entrypoints.admin")
