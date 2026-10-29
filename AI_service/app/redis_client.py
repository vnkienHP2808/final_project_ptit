"""Compatibility import; implementation lives in app.infrastructure.messaging.redis."""

from app._compat import redirect

redirect(__name__, "app.infrastructure.messaging.redis")
