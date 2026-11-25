"""Legal bases of the period VAT and PIT calculators (spec 2026-11-16 §6). Pure data.

Like the CIT derivation's Điều 7 (cit_income.DERIVATION_BASIS), they are (document, passage path) pairs pinned at
run time, not calculator_rules rows: that table and its reviewer API only validate CIT rules. Each carries a quote
that tests/integration/test_period_bases_in_corpus.py finds in exactly one active passage at that path; the quote
is what a code-made statement cites.
"""

from app.shared.calculation import LegalBasis


def _basis(document: str, path: str, quote: str) -> LegalBasis:
    return LegalBasis("", document, path, "", quote)


BASES: dict[str, LegalBasis] = {
    "vat.formula": _basis(
        "114/VBHN-VPQH", "Điều 11 > Khoản 1–3",
        "Số thuế giá trị gia tăng phải nộp theo phương pháp khấu trừ thuế bằng số thuế giá trị gia tăng đầu ra trừ "
        "số thuế giá trị gia tăng đầu vào được khấu trừ"),
    "vat.carry_forward": _basis(
        "114/VBHN-VPQH", "Điều 14 > Khoản 1 > Điểm c, d, đ",
        "chưa được khấu trừ hết trong tháng, quý thì được khấu trừ vào tháng, quý tiếp theo"),
    "vat.non_cash": _basis(
        "18/VBHN-BTC", "Điều 23 > Khoản 11–13",
        "từng lần có giá trị từ 05 triệu đồng trở lên không có chứng từ thanh toán không dùng tiền mặt"),
    "vat.quarterly": _basis(
        "89/2026/TT-BTC", "Điều 19 > Khoản 1 > Điểm b (phần 1/2)",
        "năm trước liền kề từ 50 tỷ đồng trở xuống thì được lựa chọn khai thuế giá trị gia tăng theo quý"),
    "filing.deadline": _basis(
        "252/2026/NĐ-CP", "Điều 10 > Khoản 1–5",
        "Đối với loại thuế khai theo quý, thời hạn nộp hồ sơ khai thuế chậm nhất là ngày cuối cùng của tháng đầu "
        "của quý tiếp theo quý phát sinh nghĩa vụ thuế"),
    "pit.salary_quarterly": _basis(
        "89/2026/TT-BTC", "Điều 22 > Khoản 1 > Điểm a (phần 1/2)",
        "Tổ chức, cá nhân trả thu nhập từ tiền lương, tiền công thực hiện khai số thuế thu nhập cá nhân đã khấu trừ "
        "của cá nhân nhận thu nhập theo quý"),
}
