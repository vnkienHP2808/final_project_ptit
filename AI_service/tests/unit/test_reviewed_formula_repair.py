import hashlib
import json

import pytest

from app.modules.ingestion.reviewed_transcriptions import reviewed_transcription
from app.modules.tax_qa.domain.source_integrity import exclude_reviewed_rows
from scripts.repair_reviewed_formula import repaired_content

BAD = ("Thu nhập tính thuế | = | Thu nhập chịu thuế | - | Thu nhập được miễn thuế | + | "
       "Các khoản lỗ được kết chuyển theo quy định")
GOOD = BAD.replace("- | Thu", "- | (Thu") + ")"
REVIEW = {"row": BAD, "visual_transcription": GOOD,
          "row_sha256": hashlib.sha256(BAD.casefold().encode()).hexdigest()}


def test_source_repair_changes_only_reviewed_equation_and_preserves_quarantine_for_old_rows():
    before = "Điều 7\n" + BAD + "\nNội dung khác."
    after = repaired_content(before, REVIEW)
    assert after == "Điều 7\n" + GOOD + "\nNội dung khác."
    assert exclude_reviewed_rows(after) == (after, [])
    assert exclude_reviewed_rows(before)[1]


@pytest.mark.parametrize("content", ["unrelated", GOOD, BAD + "\n" + BAD])
def test_repair_refuses_changed_or_ambiguous_source(content):
    with pytest.raises(ValueError):
        repaired_content(content, REVIEW)


def test_repair_refuses_unreviewed_fingerprint():
    with pytest.raises(ValueError):
        repaired_content(BAD, {**REVIEW, "row_sha256": "bad"})


def test_ingestion_transcription_is_bound_to_exact_file_hash(tmp_path, monkeypatch):
    source = tmp_path / "source.docx"
    source.write_bytes(b"reviewed-source")
    repair = {"source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "old": BAD, "new": GOOD}
    monkeypatch.setattr(json, "loads", lambda _: {"repairs": [repair]})
    assert reviewed_transcription(source, BAD) == GOOD
    assert reviewed_transcription(source, GOOD) == GOOD
    with pytest.raises(ValueError):
        reviewed_transcription(source, "changed extraction")
    source.write_bytes(b"different-source")
    assert reviewed_transcription(source, BAD) == BAD
