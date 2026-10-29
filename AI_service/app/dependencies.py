"""Compatibility import; implementation lives in app.bootstrap."""

from app._compat import redirect

redirect(__name__, "app.bootstrap")
