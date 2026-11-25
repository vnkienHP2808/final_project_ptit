"""Compatibility import; implementation lives in app.modules.ingestion.extract."""

from app._compat import redirect

redirect(__name__, "app.modules.ingestion.extract")
