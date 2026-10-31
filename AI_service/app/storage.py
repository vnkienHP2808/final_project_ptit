"""Compatibility import; implementation lives in app.infrastructure.storage.minio."""

from app._compat import redirect

redirect(__name__, "app.infrastructure.storage.minio")
