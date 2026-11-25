import json
from datetime import date
from pathlib import Path

import pytest

from app.services.ingestion.catalog import build_catalog, extract_number, number_key

AS_OF = date(2026, 10, 15)


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _doc(number: str, file: str, **extra) -> dict:
    base = {
        "document_number": number,
        "title": f"Văn bản {number}",
        "document_type": "nghi_dinh",
        "issuer": "Chính phủ",
        "issued_date": "2025-01-10",
        "effective_from": "2025-02-01",
        "effective_to": None,
        "status_today": "con_hieu_luc",
        "source_type": "chinh_thuc",
        "file": file,
    }
    base.update(extra)
    return base


def _corpus(tmp_path: Path, root_docs=None, groups=None) -> Path:
    """Build a corpus: root manifest (plain list, paths relative to root) and group manifests."""
    if root_docs is not None:
        _write(tmp_path / "manifest.json", root_docs)
        for d in root_docs:
            (tmp_path / d["file"]).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / d["file"]).write_bytes(b"x")
    for folder, docs in (groups or {}).items():
        _write(tmp_path / folder / "manifest.json", {"folder": folder, "as_of": "2026-10-01", "documents": docs})
        for d in docs:
            (tmp_path / folder / d["file"]).write_bytes(b"x")
    return tmp_path


def _codes(catalog, number=None) -> set[str]:
    return {i.code for i in catalog.issues if number is None or i.document_number == number}


def _entry(catalog, number):
    return next(e for e in catalog.entries if e.document_number == number)


# ----------------------------------------------------------------------------- document numbers


def test_number_key_treats_nd_and_n_dash_d_alike() -> None:
    assert number_key("181/2025/NĐ-CP") == number_key("181/2025/ND-CP") == "181/2025/ND-CP"


def test_number_key_strips_year_hint_but_keeps_it_for_consolidated_texts() -> None:
    assert number_key("103/VBHN-VPQH (2025)") == "103/VBHN-VPQH@2025"
    assert number_key("88/2021/TT-BTC (bản quét gốc)") == "88/2021/TT-BTC"


def test_extract_number_from_free_text() -> None:
    assert extract_number("Luật Thuế giá trị gia tăng số 48/2024/QH15 (ngoài thư mục)") == "48/2024/QH15"
    assert extract_number("không có số") is None


# ----------------------------------------------------------------------------- files and layout


def test_root_and_group_paths_are_resolved_relative_to_corpus(tmp_path: Path) -> None:
    corpus = _corpus(
        tmp_path,
        root_docs=[_doc("48/2024/QH15", "van_ban/48_2024_QH15.pdf", document_type="luat")],
        groups={"nhom_B_sac_thue_khac": [_doc("10/2022/NĐ-CP", "10_2022_ND-CP.docx", tax_area="khac")]},
    )
    catalog = build_catalog(corpus, as_of=AS_OF)
    assert _entry(catalog, "48/2024/QH15").file == "van_ban/48_2024_QH15.pdf"
    assert _entry(catalog, "10/2022/NĐ-CP").file == "nhom_B_sac_thue_khac/10_2022_ND-CP.docx"
    assert _entry(catalog, "10/2022/NĐ-CP").file_format == "docx"
    assert all(e.ingest for e in catalog.entries), catalog.issues


def test_missing_file_blocks_ingest(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, groups={"nhom_C_ke_toan": [_doc("1/2020/TT-BTC", "a.pdf")]})
    (corpus / "nhom_C_ke_toan" / "a.pdf").unlink()
    catalog = build_catalog(corpus, as_of=AS_OF)
    assert "file_missing" in _codes(catalog)
    assert not _entry(catalog, "1/2020/TT-BTC").ingest


def test_file_without_text_layer_blocks_ingest(tmp_path: Path) -> None:
    doc = _doc("2/2020/TT-BTC", "b.pdf", file_check={"text_extractable": False})
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_C_ke_toan": [doc]}), as_of=AS_OF)
    assert "no_text_layer" in _codes(catalog)
    assert not _entry(catalog, "2/2020/TT-BTC").ingest


# ----------------------------------------------------------------------------- validity and dates


@pytest.mark.parametrize(
    ("raw", "validity"),
    [
        ("con_hieu_luc", "in_force"),
        ("con_hieu_luc_da_sua_doi", "in_force"),
        ("het_hieu_luc_mot_phan", "partially_expired"),
        ("chua_co_hieu_luc", "not_yet_in_force"),
        ("chua_hieu_luc", "not_yet_in_force"),
    ],
)
def test_status_today_maps_to_validity(tmp_path: Path, raw: str, validity: str) -> None:
    extra = {"effective_from": "2027-01-01"} if validity == "not_yet_in_force" else {}
    doc = _doc("3/2020/NĐ-CP", "c.pdf", status_today=raw, **extra)
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_B_sac_thue_khac": [doc]}), as_of=AS_OF)
    assert _entry(catalog, "3/2020/NĐ-CP").validity == validity


def test_unknown_status_is_an_error(tmp_path: Path) -> None:
    doc = _doc("4/2020/NĐ-CP", "d.pdf", status_today=None)
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_B_sac_thue_khac": [doc]}), as_of=AS_OF)
    assert "unknown_status" in _codes(catalog)
    assert not _entry(catalog, "4/2020/NĐ-CP").ingest


def test_expired_without_end_date_is_an_error(tmp_path: Path) -> None:
    """Retrieval filters on effective_to: without it an expired text would be served as current law."""
    doc = _doc("5/2018/NĐ-CP", "e.pdf", status_today="het_hieu_luc")
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_D_het_hieu_luc": [doc]}), as_of=AS_OF)
    assert "expired_without_end_date" in _codes(catalog)
    assert not _entry(catalog, "5/2018/NĐ-CP").ingest


def test_in_force_but_end_date_passed_is_an_error(tmp_path: Path) -> None:
    doc = _doc("6/2020/NĐ-CP", "f.pdf", effective_to="2026-06-30")
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_B_sac_thue_khac": [doc]}), as_of=AS_OF)
    assert "status_contradicts_dates" in _codes(catalog)


def test_not_yet_in_force_whose_start_date_passed_is_flagged(tmp_path: Path) -> None:
    doc = _doc("7/2026/NĐ-CP", "g.pdf", status_today="chua_hieu_luc", effective_from="2026-09-01")
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_B_sac_thue_khac": [doc]}), as_of=AS_OF)
    assert "status_contradicts_dates" in _codes(catalog)


def test_end_date_must_be_after_start_date(tmp_path: Path) -> None:
    doc = _doc("8/2020/NĐ-CP", "h.pdf", status_today="het_hieu_luc", effective_to="2025-02-01")
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_D_het_hieu_luc": [doc]}), as_of=AS_OF)
    assert "invalid_date_range" in _codes(catalog)
    assert not _entry(catalog, "8/2020/NĐ-CP").ingest


def test_official_letter_takes_issue_date_as_start_date(tmp_path: Path) -> None:
    doc = _doc("7021/CT-QLNT", "cv.pdf", document_type="cong_van", status_today="tham_khao", effective_from=None)
    doc.pop("effective_to")
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_A1_cong_van_gtgt": [doc]}), as_of=AS_OF)
    entry = _entry(catalog, "7021/CT-QLNT")
    assert entry.validity == "reference"
    assert entry.effective_from == date(2025, 1, 10)
    assert entry.effective_from_derived
    assert entry.ingest


# ----------------------------------------------------------------------------- duplicates and preference


def test_same_document_in_two_folders_is_ingested_once(tmp_path: Path) -> None:
    corpus = _corpus(
        tmp_path,
        root_docs=[_doc("102/2021/NĐ-CP", "van_ban/102.pdf")],
        groups={"nhom_C_ke_toan": [_doc("102/2021/NĐ-CP", "102.pdf")]},
    )
    catalog = build_catalog(corpus, as_of=AS_OF)
    copies = [e for e in catalog.entries if e.key == "102/2021/ND-CP"]
    assert [e.ingest for e in copies] == [True, False]
    assert "duplicate" in _codes(catalog)


def test_consolidated_texts_with_same_number_but_different_years_are_distinct(tmp_path: Path) -> None:
    docs = [
        _doc(
            "01/VBHN-VPQH (2016)",
            "a.pdf",
            document_type="van_ban_hop_nhat",
            status_today="het_hieu_luc",
            effective_from="2009-01-01",
            effective_to="2025-07-01",
        ),
        _doc(
            "01/VBHN-VPQH (2023)",
            "b.pdf",
            document_type="van_ban_hop_nhat",
            status_today="het_hieu_luc",
            effective_from="2009-01-01",
            effective_to="2025-07-01",
        ),
    ]
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_D_het_hieu_luc": docs}), as_of=AS_OF)
    assert "duplicate" not in _codes(catalog)


def test_non_preferred_original_is_skipped_in_favour_of_consolidated_text(tmp_path: Path) -> None:
    docs = [
        _doc("97/2015/QH13", "a.pdf", preferred=False, tax_area="khac"),
        _doc("92/VBHN-VPQH", "b.docx", preferred=True, document_type="van_ban_hop_nhat", tax_area="khac"),
    ]
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_B_sac_thue_khac": docs}), as_of=AS_OF)
    assert not _entry(catalog, "97/2015/QH13").ingest
    assert _entry(catalog, "97/2015/QH13").skip_reason == "not_preferred"
    assert _entry(catalog, "92/VBHN-VPQH").ingest


def test_consolidated_text_overlapping_an_ingested_original_is_flagged(tmp_path: Path) -> None:
    root = [
        _doc("48/2024/QH15", "van_ban/48.pdf", document_type="luat"),
        _doc(
            "114/VBHN-VPQH",
            "van_ban/114.docx",
            document_type="van_ban_hop_nhat",
            title="Văn bản hợp nhất Luật Thuế GTGT 48/2024/QH15",
            effective_from=None,
        ),
    ]
    catalog = build_catalog(_corpus(tmp_path, root_docs=root), as_of=AS_OF)
    assert "overlaps_consolidated_text" in _codes(catalog, "48/2024/QH15")


# ----------------------------------------------------------------------------- relations and tags


def test_relations_are_resolved_against_the_corpus(tmp_path: Path) -> None:
    corpus = _corpus(
        tmp_path,
        root_docs=[_doc("48/2024/QH15", "van_ban/48.pdf", replaces=["13/2008/QH12"], amends=["181/2025/ND-CP"])],
        groups={
            "nhom_D_het_hieu_luc": [
                _doc(
                    "181/2025/NĐ-CP",
                    "181.pdf",
                    status_today="het_hieu_luc_mot_phan",
                    replaced_by=["Luật số 99/2026/QH16 (ngoài thư mục)"],
                ),
            ]
        },
    )
    catalog = build_catalog(corpus, as_of=AS_OF)
    rels = {(r.source_key, r.relation_type, r.target_key, r.resolved) for r in catalog.relations}
    assert ("48/2024/QH15", "replaces", "13/2008/QH12", False) in rels
    assert ("48/2024/QH15", "amends", "181/2025/ND-CP", True) in rels
    assert ("99/2026/QH16", "replaces", "181/2025/ND-CP", False) in rels


def test_amendment_relation_preserves_reviewed_affected_paths(tmp_path: Path) -> None:
    corpus = _corpus(
        tmp_path,
        root_docs=[
            _doc("10/2025/NĐ-CP", "old.pdf"),
            _doc(
                "20/2026/NĐ-CP",
                "new.pdf",
                amends=[{"target": "10/2025/NĐ-CP", "affected_paths": ["Điều 66", "Điều 30", "Điều 66"]}],
            ),
        ],
    )
    relation = build_catalog(corpus, as_of=AS_OF).relations[0]
    assert relation.target_key == "10/2025/ND-CP"
    assert relation.affected_paths == ["Điều 30", "Điều 66"]


def test_tax_types_come_from_tax_area_and_folder(tmp_path: Path) -> None:
    corpus = _corpus(
        tmp_path,
        groups={
            "nhom_B_sac_thue_khac": [
                _doc("1/2025/NĐ-CP", "a.pdf", tax_area="TNCN"),
                _doc("2/2025/NĐ-CP", "b.pdf", tax_area="ho_kinh_doanh"),
                _doc("3/2025/NĐ-CP", "c.pdf", tax_area="TTDB"),
            ],
            "nhom_A1_cong_van_gtgt": [
                _doc("9/CT-QLNT", "d.pdf", document_type="cong_van", status_today="tham_khao", title="Về thuế")
            ],
        },
    )
    catalog = build_catalog(corpus, as_of=AS_OF)
    assert _entry(catalog, "1/2025/NĐ-CP").tax_types == ["PIT"]
    assert _entry(catalog, "2/2025/NĐ-CP").tax_types == ["HKD", "PIT", "VAT"]
    assert _entry(catalog, "3/2025/NĐ-CP").tax_types == ["SCT"]
    assert "TTDB" in _entry(catalog, "3/2025/NĐ-CP").topics
    assert _entry(catalog, "9/CT-QLNT").tax_types == ["VAT"]


def test_title_keywords_add_topic_codes(tmp_path: Path) -> None:
    root = [
        _doc("123/2020/NĐ-CP", "van_ban/a.pdf", title="Nghị định quy định về hóa đơn, chứng từ"),
        _doc("125/2020/NĐ-CP", "van_ban/b.pdf", title="Nghị định quy định xử phạt vi phạm hành chính về thuế, hóa đơn"),
        _doc("1/2025/NĐ-CP", "van_ban/c.pdf", title="Nghị định về một nội dung khác"),
    ]
    groups = {
        "nhom_A2_cong_van_hoa_don": [
            _doc("7/CT-CS", "d.pdf", document_type="cong_van", status_today="tham_khao", title="Về chính sách thuế")
        ],
        "nhom_C_ke_toan": [_doc("2/2025/TT-BTC", "e.pdf", title="Thông tư hướng dẫn chế độ kế toán")],
    }
    catalog = build_catalog(_corpus(tmp_path, root_docs=root, groups=groups), as_of=AS_OF)
    assert _entry(catalog, "123/2020/NĐ-CP").tax_types == ["INVOICE"]
    assert _entry(catalog, "125/2020/NĐ-CP").tax_types == ["INVOICE", "PENALTY"]
    assert _entry(catalog, "1/2025/NĐ-CP").tax_types == ["OTHER"]
    assert _entry(catalog, "7/CT-CS").tax_types == ["INVOICE"]
    assert _entry(catalog, "2/2025/TT-BTC").tax_types == ["ACCOUNTING"]


# ----------------------------------------------------------------------------- official letters


def _letter(number: str, file: str, bases: list[str], issued: str = "2025-08-01") -> dict:
    return _doc(
        number,
        file,
        document_type="cong_van",
        status_today="tham_khao",
        issued_date=issued,
        effective_from=None,
        legal_bases=bases,
        title="Về hóa đơn",
    )


def _letter_corpus(tmp_path: Path, letters: list[dict]) -> Path:
    root = [
        _doc(
            "123/2020/NĐ-CP",
            "van_ban/123.pdf",
            status_today="het_hieu_luc",
            effective_from="2022-07-01",
            effective_to="2026-07-01",
        ),
        _doc(
            "70/2025/NĐ-CP",
            "van_ban/70.pdf",
            status_today="het_hieu_luc",
            effective_from="2025-06-01",
            effective_to="2026-07-01",
        ),
        _doc("254/2026/NĐ-CP", "van_ban/254.docx", effective_from="2026-07-01"),
    ]
    return _corpus(tmp_path, root_docs=root, groups={"nhom_A2_cong_van_hoa_don": letters})


def test_letter_ends_when_all_its_bases_in_the_corpus_end(tmp_path: Path) -> None:
    letters = [_letter("1/CT-CS", "a.pdf", ["123/2020/NĐ-CP", "70/2025/ND-CP", "51/2010/NĐ-CP"])]
    catalog = build_catalog(_letter_corpus(tmp_path, letters), as_of=AS_OF)
    letter = _entry(catalog, "1/CT-CS")
    assert letter.effective_to == date(2026, 7, 1)
    assert letter.effective_to_derived
    assert letter.stale_bases == ["123/2020/NĐ-CP", "70/2025/NĐ-CP"]
    assert letter.ingest  # still answers questions about dates before 01/07/2026
    assert "end_date_from_bases" in _codes(catalog, "1/CT-CS")


def test_letter_with_a_base_still_in_force_keeps_no_end_date(tmp_path: Path) -> None:
    letters = [_letter("2/CT-CS", "b.pdf", ["123/2020/NĐ-CP", "254/2026/NĐ-CP"])]
    catalog = build_catalog(_letter_corpus(tmp_path, letters), as_of=AS_OF)
    letter = _entry(catalog, "2/CT-CS")
    assert letter.effective_to is None
    assert letter.stale_bases == ["123/2020/NĐ-CP"]
    assert "partly_stale_bases" in _codes(catalog, "2/CT-CS")


def test_letter_issued_after_its_bases_ended_is_flagged_not_hidden(tmp_path: Path) -> None:
    letters = [_letter("3/CT-CS", "c.pdf", ["123/2020/NĐ-CP"], issued="2026-08-01")]
    catalog = build_catalog(_letter_corpus(tmp_path, letters), as_of=AS_OF)
    letter = _entry(catalog, "3/CT-CS")
    assert letter.effective_to is None
    assert letter.ingest
    assert "issued_after_bases_ended" in _codes(catalog, "3/CT-CS")


def test_letter_whose_bases_are_all_outside_the_corpus_is_untouched(tmp_path: Path) -> None:
    letters = [_letter("4/CT-CS", "d.pdf", ["38/2015/TT-BTC"])]
    catalog = build_catalog(_letter_corpus(tmp_path, letters), as_of=AS_OF)
    letter = _entry(catalog, "4/CT-CS")
    assert letter.effective_to is None and letter.stale_bases == []


def test_catalog_serializes_to_json(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, root_docs=[_doc("48/2024/QH15", "van_ban/48.pdf")])
    data = build_catalog(corpus, as_of=AS_OF).to_dict()
    text = json.dumps(data, ensure_ascii=False)
    assert data["as_of"] == "2026-10-15"
    assert data["entries"][0]["db"]["source_type"] == "legal"
    assert "48/2024/QH15" in text


# ----------------------------------------------------------------------------- derived end dates


def test_end_date_is_derived_from_a_replacing_document_in_the_corpus(tmp_path: Path) -> None:
    docs = [
        _doc("109/2025/QH15", "a.docx", document_type="luat", effective_from="2026-07-01", replaces=["26/2012/QH13"]),
        _doc("26/2012/QH13", "b.pdf", document_type="luat", status_today="het_hieu_luc", effective_from="2013-07-01"),
    ]
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_B_sac_thue_khac": docs}), as_of=AS_OF)
    old = _entry(catalog, "26/2012/QH13")
    assert old.effective_to == date(2026, 7, 1)
    assert old.effective_to_derived
    assert old.ingest
    assert "expired_without_end_date" not in _codes(catalog)
    assert "end_date_from_replacement" in _codes(catalog, "26/2012/QH13")


def test_consolidated_text_ends_when_its_base_law_is_replaced(tmp_path: Path) -> None:
    """A VBHN of an old law stays 'in force' in the manifest after the law itself was replaced."""
    groups = {
        "nhom_B_sac_thue_khac": [
            _doc(
                "109/2025/QH15", "a.docx", document_type="luat", effective_from="2026-07-01", replaces=["04/2007/QH12"]
            ),
        ],
        "nhom_D_con_hieu_luc_tach_ra": [
            _doc(
                "103/VBHN-VPQH (2025)",
                "b.pdf",
                document_type="van_ban_hop_nhat",
                effective_from="2009-01-01",
                title="Luật Thuế TNCN (văn bản hợp nhất 2025: Luật 04/2007/QH12 và các luật sửa đổi 26/2012/QH13)",
            ),
        ],
    }
    catalog = build_catalog(_corpus(tmp_path, groups=groups), as_of=AS_OF)
    vbhn = _entry(catalog, "103/VBHN-VPQH")
    assert vbhn.effective_to == date(2026, 7, 1)
    assert vbhn.effective_to_derived
    assert vbhn.ingest  # kept for questions about earlier dates; the date filter hides it today
    assert "status_contradicts_dates" in _codes(catalog, "103/VBHN-VPQH")


def test_overlap_is_not_flagged_when_validity_periods_do_not_meet(tmp_path: Path) -> None:
    root = [
        _doc("48/2024/QH15", "van_ban/48.pdf", document_type="luat", effective_from="2025-07-01"),
        _doc(
            "01/VBHN-VPQH (2016)",
            "van_ban/01.pdf",
            document_type="van_ban_hop_nhat",
            status_today="het_hieu_luc",
            effective_from="2009-01-01",
            effective_to="2025-07-01",
            notes="Ngày hết hiệu lực suy ra từ Luật 48/2024/QH15",
        ),
    ]
    catalog = build_catalog(_corpus(tmp_path, root_docs=root), as_of=AS_OF)
    assert "overlaps_consolidated_text" not in _codes(catalog)


def test_overlap_is_found_through_the_notes_of_the_consolidated_text(tmp_path: Path) -> None:
    root = [
        _doc("48/2024/QH15", "van_ban/48.pdf", document_type="luat"),
        _doc(
            "114/VBHN-VPQH",
            "van_ban/114.docx",
            document_type="van_ban_hop_nhat",
            effective_from=None,
            title="Văn bản hợp nhất Luật Thuế giá trị gia tăng",
            notes="Hợp nhất Luật 48/2024/QH15 với Luật 90/2025/QH15",
        ),
    ]
    catalog = build_catalog(_corpus(tmp_path, root_docs=root), as_of=AS_OF)
    assert "overlaps_consolidated_text" in _codes(catalog, "48/2024/QH15")


def test_problems_of_an_excluded_entry_do_not_count_as_errors(tmp_path: Path) -> None:
    doc = _doc("88/2021/TT-BTC (bản quét gốc)", "scan.pdf", status_today=None, preferred=False)
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_C_ke_toan": [doc]}), as_of=AS_OF)
    entry = _entry(catalog, "88/2021/TT-BTC")
    assert entry.skip_reason == "not_preferred"
    assert {i.severity for i in catalog.issues} == {"info"}


def test_reviewed_overlap_is_downgraded_to_info(tmp_path: Path) -> None:
    """`overlap_reviewed` records that a reviewer kept both texts on purpose (e.g. a multi-law amending act)."""
    root = [
        _doc("108/2025/QH15", "van_ban/108.docx", document_type="luat", overlap_reviewed=["41/VBHN-VPQH"]),
        _doc(
            "41/VBHN-VPQH",
            "van_ban/41.docx",
            document_type="van_ban_hop_nhat",
            effective_from=None,
            title="Văn bản hợp nhất Luật Kế toán (hợp nhất Luật 88/2015/QH13 với Luật Quản lý thuế 108/2025/QH15)",
        ),
    ]
    catalog = build_catalog(_corpus(tmp_path, root_docs=root), as_of=AS_OF)
    overlap = [i for i in catalog.issues if i.code == "overlaps_consolidated_text"]
    assert [i.severity for i in overlap] == ["info"]


def test_last_day_in_force_is_stored_as_exclusive_end_date(tmp_path: Path) -> None:
    docs = [
        _doc("1/2024/NĐ-CP", "a.pdf", status_today="het_hieu_luc", effective_to="2024-12-31"),  # "đến hết 31/12"
        _doc("2/2020/NĐ-CP", "b.pdf", status_today="het_hieu_luc", effective_to="2022-07-01"),  # "từ 01/7"
    ]
    catalog = build_catalog(_corpus(tmp_path, groups={"nhom_D_het_hieu_luc": docs}), as_of=AS_OF)
    assert _entry(catalog, "1/2024/NĐ-CP").effective_to == date(2025, 1, 1)
    assert "end_date_made_exclusive" in _codes(catalog, "1/2024/NĐ-CP")
    assert _entry(catalog, "2/2020/NĐ-CP").effective_to == date(2022, 7, 1)
    assert "end_date_made_exclusive" not in _codes(catalog, "2/2020/NĐ-CP")
