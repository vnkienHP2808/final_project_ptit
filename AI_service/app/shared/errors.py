"""Application failures without transport or provider dependencies."""


class ApplicationError(Exception):
    """An expected failure that an entrypoint can translate for its transport."""

    default_code = "application_error"

    def __init__(self, message: str = "", *, code: str | None = None, extra: dict | None = None) -> None:
        super().__init__(message)
        self.code = code or self.default_code
        self.extra = dict(extra or {})  # machine-readable context added to the error body


class Unauthorized(ApplicationError):
    default_code = "invalid_token"


class NotFound(ApplicationError):
    default_code = "not_found"


class AccessDenied(ApplicationError):
    default_code = "forbidden"


class Conflict(ApplicationError):
    default_code = "conflict"


class InvalidInput(ApplicationError):
    default_code = "invalid_input"


class ServiceUnavailable(ApplicationError):
    default_code = "not_ready"


class LLMError(Exception):
    """Base class for gateway failures."""


class LLMUnavailableError(LLMError):
    """Primary and fallback models both failed."""


class LLMOutputError(LLMError):
    """The model answered but not in the requested structure."""


class JevUnavailableError(LLMError):
    """An enabled experimental decision layer could not return a complete valid decision."""


class WebSearchError(Exception):
    """The web search provider failed, timed out or answered in an unexpected shape."""


class RetrievalError(Exception):
    """The chunk store is unavailable."""


class IncompleteLegalContext(RetrievalError):
    """Required legal amendments cannot be included or resolved safely."""
