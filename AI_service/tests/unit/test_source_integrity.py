from app.modules.tax_qa.domain.source_integrity import exclude_reviewed_rows, formula_subject_failures
from app.modules.tax_qa.workflows.nodes.common import response

BAD = ("Thu nhập tính thuế | = | Thu nhập chịu thuế | - | Thu nhập được miễn thuế | + | "
       "Các khoản lỗ được kết chuyển theo quy định")


def test_reviewed_bad_equation_is_excluded_without_changing_other_source_text():
    safe, rejected = exclude_reviewed_rows("Điều 7.\n" + BAD + "\nMột đoạn khác.")
    assert safe == "Điều 7.\nMột đoạn khác."
    assert len(rejected) == 1


def test_grouped_equation_and_unreviewed_rows_are_not_rewritten():
    corrected = BAD.replace("- | Thu", "- | (Thu") + ")"
    assert exclude_reviewed_rows(corrected) == (corrected, [])
    assert exclude_reviewed_rows("A | = | B | - | C | + | D") == ("A | = | B | - | C | + | D", [])


def test_equation_cannot_change_its_subject():
    answer = {"answer": "Thu nhập tính thuế được xác định bằng doanh thu trừ chi phí. [C1]",
              "citations": [{"quote": "Thu nhập chịu thuế | = | Doanh thu | - | Chi phí"}],
              "evidence_bindings": {"claims": [[1]]}}
    assert formula_subject_failures(answer) == [1]
    answer["answer"] = "Thu nhập chịu thuế được xác định bằng doanh thu trừ chi phí. [C1]"
    assert formula_subject_failures(answer) == []


def test_source_gap_cannot_be_presented_as_high_confidence_complete_advice():
    result = response({"source_integrity_warnings": [{"reason": "missing grouping"}]},
                      answer="Supported part", confidence=0.99)
    assert result["needs_expert"] and result["confidence"] <= 0.3
    assert result["citation_check"]["source_integrity_review_required"]


def test_formula_heading_is_not_part_of_the_left_hand_quantity():
    quote = ("Thu nhập chịu thuế quy định tại khoản 1 Điều này được xác định như sau: "
             "Thu nhập chịu thuế | = | Doanh thu | - | Các khoản chi được trừ | + | Các khoản thu nhập khác")
    answer = {"answer": "Thu nhập chịu thuế = Doanh thu – Các khoản chi được trừ + Các khoản thu nhập khác. [C1]",
              "citations": [{"quote": quote}], "evidence_bindings": {"claims": [[1]]}}
    assert formula_subject_failures(answer) == []
    answer["answer"] = "Thu nhập tính thuế = Doanh thu – Các khoản chi được trừ + Các khoản thu nhập khác. [C1]"
    assert formula_subject_failures(answer) == [1]
