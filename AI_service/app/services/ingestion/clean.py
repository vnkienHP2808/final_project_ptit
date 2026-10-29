"""Compatibility import; implementation lives in app.modules.ingestion.domain.clean."""

from app._compat import redirect

redirect(__name__, "app.modules.ingestion.domain.clean")
