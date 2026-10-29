"""Compatibility import; implementation lives in app.modules.ingestion.api."""

from app._compat import redirect

redirect(__name__, "app.modules.ingestion.api")
