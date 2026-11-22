"""A database error reading the ERP surfaces as ServiceUnavailable, never as a raw SQLAlchemyError."""

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.infrastructure.erp.reader import ERPDataTool
from app.shared.errors import ServiceUnavailable


class BrokenEngine:
    def begin(self):
        raise SQLAlchemyError("connection lost")


@pytest.mark.parametrize("read", ["tax_categories", "tax_profile"])
async def test_a_database_error_reading_the_erp_is_service_unavailable(read):
    with pytest.raises(ServiceUnavailable):
        await getattr(ERPDataTool(BrokenEngine()), read)()
