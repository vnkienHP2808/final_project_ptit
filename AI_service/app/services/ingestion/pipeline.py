"""Compatibility import for the ingestion constructor."""

from app._compat import redirect

redirect(__name__, "app.infrastructure.legacy_ingestion")
