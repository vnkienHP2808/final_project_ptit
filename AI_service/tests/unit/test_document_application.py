"""Document entrypoints delegate IO through the registration and storage contracts."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.ingestion.service import DocumentService
from app.shared.errors import NotFound


@pytest.mark.parametrize("method", ["status", "validity"])
async def test_unknown_document_is_an_application_error(method):
    registry = SimpleNamespace(status=AsyncMock(return_value=None), validity=AsyncMock(return_value=None))
    with pytest.raises(NotFound, match="Document not found"):
        await getattr(DocumentService(registry, SimpleNamespace()), method)("missing")
