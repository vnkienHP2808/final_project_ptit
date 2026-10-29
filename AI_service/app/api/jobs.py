"""Compatibility import; implementation lives in app.entrypoints.jobs."""

from app._compat import redirect

redirect(__name__, "app.entrypoints.jobs")
