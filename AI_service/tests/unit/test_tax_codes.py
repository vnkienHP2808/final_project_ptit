from app.tax_codes import guess_codes, normalize, question_code, retrieval_codes


def test_guess_codes_finds_taxes_and_topics() -> None:
    assert guess_codes("Nghị định quy định về hóa đơn, chứng từ") == ["INVOICE"]
    assert set(guess_codes("Xử phạt vi phạm hành chính về thuế, hóa đơn")) == {"INVOICE", "PENALTY"}
    assert guess_codes("Luật Thuế tiêu thụ đặc biệt") == ["SCT"]
    assert guess_codes("Lệ phí trước bạ") == ["FEE"]
    assert set(guess_codes("thuế đối với hộ kinh doanh")) == {"HKD"}
    assert guess_codes("quy định chung") == ["OTHER"]


def test_fee_keywords_do_not_match_ordinary_costs() -> None:
    assert "FEE" not in guess_codes("chi phí được trừ khi tính thuế thu nhập doanh nghiệp")


def test_normalize_drops_unknown_codes_and_redundant_other() -> None:
    assert normalize(["vat", "OTHER", "BOGUS", "INVOICE"]) == ["INVOICE", "VAT"]
    assert normalize(["other"]) == ["OTHER"]
    assert normalize([]) == []


def test_question_code_prefers_a_single_tax() -> None:
    assert question_code(["VAT", "INVOICE"]) == "VAT"
    assert question_code(["INVOICE"]) == "INVOICE"
    assert question_code(["VAT", "PIT"]) == "OTHER"
    assert question_code(["OTHER"]) == "OTHER"


def test_retrieval_codes_add_cross_cutting_topics_to_a_tax() -> None:
    codes = retrieval_codes(["PIT"])
    assert codes is not None
    assert {"PIT", "INVOICE", "TAX_ADMIN", "PENALTY", "HKD", "OTHER"} <= set(codes)
    assert "ACCOUNTING" not in codes
    assert "VAT" not in codes and "SCT" not in codes


def test_topic_or_unknown_questions_are_not_filtered() -> None:
    assert retrieval_codes(["INVOICE"]) is None
    assert retrieval_codes(["OTHER"]) is None
    assert retrieval_codes(None) is None
