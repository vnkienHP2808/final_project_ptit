"""Compatibility import; implementation lives in app.modules.ingestion.catalog."""

from app._compat import redirect

redirect(__name__, "app.modules.ingestion.catalog")
