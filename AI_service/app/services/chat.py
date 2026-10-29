"""Compatibility import for app.entrypoints.legacy_chat."""

from app._compat import redirect

redirect(__name__, "app.entrypoints.legacy_chat")
