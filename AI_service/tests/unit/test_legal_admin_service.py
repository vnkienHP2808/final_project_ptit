"""Upload checks that run before any storage or database work."""

from types import SimpleNamespace

import pytest

from app.modules.ingestion.admin_service import LegalAdminService, check_tax_types
from app.shared.errors import InvalidInput


def service(max_bytes: int = 10) -> LegalAdminService:
    return LegalAdminService(lambda: None, SimpleNamespace(), None, max_bytes)


def test_upload_checks_type_size_and_emptiness_before_any_io():
    assert service().check_upload("C/dir/law.docx", b"x") == "law.docx"
    cases = [("law.exe", b"x", "invalid_input"), ("law.docx", b"", "empty_file"),
             ("law.docx", b"x" * 11, "file_too_large")]
    for filename, content, code in cases:
        with pytest.raises(InvalidInput) as exc:
            service().check_upload(filename, content)
        assert exc.value.code == code


def test_tax_types_must_be_known_codes():
    assert check_tax_types(None) is None
    assert check_tax_types(["VAT", "VAT", "CIT"]) == ["VAT", "CIT"]
    with pytest.raises(InvalidInput):
        check_tax_types(["VAT", "NOPE"])
