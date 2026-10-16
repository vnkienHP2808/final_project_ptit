# ruff: noqa: E501  (Vietnamese question and answer text)
"""Assemble the proposed 50-question golden set from reviewed candidates plus hand-written questions.

    uv run python -m tests.eval.build_golden_proposed

Inputs: golden_candidates.jsonl (LLM drafts). Rows kept from the drafts and the hand-written rows both carry a
`slot` (the proposed id, 1..50) so ids stay stable when a question is rewritten.
Every expected chunk is looked up by (document number, structure path) or id, and the build FAILS if a chunk is
missing or not in force at the row's `as_of_date`.
Outputs: golden_qa_proposed.jsonl and GOLDEN_PROPOSED_REVIEW.md (a person still has to approve them).
"""

import asyncio
import json
from datetime import date
from pathlib import Path

from sqlalchemy import text

from app.db import get_session_factory

HERE = Path(__file__).parent
TODAY = "2026-10-16"

# (document number, structure path) of chunks cited by the hand-written rows
SRC = {
    "hkd_old": ("40/2021/TT-BTC", "Điều 4 > Khoản 1–3"),
    "hkd_new": ("68/2026/NĐ-CP", "Điều 3 > Khoản 1–2"),
    "hkd_141": ("141/2026/NĐ-CP", "Điều 1 > Khoản 1–2"),
    "hkd_quarter": ("68/2026/NĐ-CP", "Điều 10 > Khoản 1–2"),
    "hkd_pit": ("68/2026/NĐ-CP", "Điều 4 > Khoản 1–3"),
    "inv_old": ("123/2020/NĐ-CP", "Điều 9 > Khoản 1–3"),
    "inv_new": ("254/2026/NĐ-CP", "Điều 9 > Khoản 1–3"),
    "amend_old": ("38/2019/QH14", "Điều 47 > Khoản 1–5"),
    "amend_new": ("108/2025/QH15", "Điều 12 > Khoản 5 > Điểm a–d"),
    "amend_explanation": ("252/2026/NĐ-CP", "Điều 12 > Khoản 7–10"),
    "penalty_limitation": ("108/2025/QH15", "Điều 44 > Khoản 5–10"),
    "penalty_new": ("108/2025/QH15", "Điều 44 > Khoản 1–2"),
    "wrong_def": ("108/2025/QH15", "Điều 45 > Khoản 1–3"),
    "late_pay": ("108/2025/QH15", "Điều 16 > Khoản 1"),
    "cit_141": ("141/2026/NĐ-CP", "Điều 2"),
    "cit_141_transition": ("141/2026/NĐ-CP", "Điều 4 > Khoản 1–3"),
    "sme_new": ("20/2026/NĐ-CP", "Điều 7 > Khoản 3"),
    "ext_scope": ("245/2026/NĐ-CP", "Điều 1 > Khoản 1–2"),
    "ext_time": ("245/2026/NĐ-CP", "Điều 2 > Khoản 1–2"),
    "ext_supp": ("245/2026/NĐ-CP", "Điều 2 > Khoản 3–5"),
    "ext_proc": ("245/2026/NĐ-CP", "Điều 3 > Khoản 1–2"),
    "ext_late": ("245/2026/NĐ-CP", "Điều 3 > Khoản 3–5"),
    "rent_ext": ("245/2026/NĐ-CP", "Điều 4"),
    "refund_18": ("18/2026/TT-BTC", "Điều 5 > Khoản 1–2"),
    "refund_50": ("50/2026/TT-BTC", "Điều 2"),
    "pen_125": ("125/2020/NĐ-CP", "Điều 31 > Khoản 1–2"),
    "pen_310": ("310/2025/NĐ-CP", "Điều 1 > Khoản 18"),
    "audit_old": ("38/2019/QH14", "Điều 50 > Khoản 4–5"),
    "audit_new": ("108/2025/QH15", "Điều 24 > Khoản 1–2"),
    "audit_252": ("252/2026/NĐ-CP", "Điều 36 > Khoản 2 > Điểm b"),
}

# candidate id (golden_candidates.jsonl) -> slot (= proposed id) for the rows kept from the LLM drafts
KEEP = {
    1: 1,
    6: 3,
    8: 4,
    11: 5,
    13: 6,
    14: 7,
    15: 8,
    16: 9,
    17: 10,
    18: 11,
    19: 12,
    20: 13,
    21: 14,
    26: 16,
    28: 17,
    30: 18,
    31: 19,
    32: 20,  # single_clause
    36: 21,
    40: 22,
    42: 23,  # multi_hop
    58: 37,
    59: 38,
    60: 39,
    63: 40,
    64: 41,
    65: 42,
    67: 43,
    68: 44,  # out_of_scope
    72: 45,
    77: 46,  # ambiguous
}
OVERRIDES = {
    36: {
        "query": "Tôi có cửa hàng tạp hóa nhỏ, dự kiến doanh thu năm 2026 khoảng 800 triệu đồng. Do bận việc gia đình nên tôi chưa nộp hồ sơ thuế quý 1 năm 2026 và cũng chưa báo số tài khoản ngân hàng cho cơ quan thuế. Hạn chót để tôi bổ sung thông báo số tài khoản là ngày nào?",
        "as_of_date": "2026-07-10",
        "reference_answer": "Hạn chót gửi Thông báo số tài khoản/số hiệu ví điện tử (Mẫu số 01/BK-STK) là ngày 31/7/2026. Tại mốc 10/7/2026 vẫn còn thời hạn.",
        "note": "Mốc đặt ở 10/7/2026 để hạn 31/7/2026 chưa qua; nếu hỏi sau 31/7/2026 thì hạn đã quá, nguồn không nêu hệ quả.",
    },
    72: {
        "query": "Bên công ty mình mới mua một chiếc xe 7 chỗ giá chưa thuế là 2 tỷ đồng. Kế toán hỏi mình là tiền thuế GTGT đầu vào cho xe này có được khấu trừ hết không?",
        "reference_answer": "Cần hỏi lại mục đích sử dụng xe: có dùng vào kinh doanh vận chuyển hàng hóa, hành khách, kinh doanh du lịch, khách sạn, hoặc làm mẫu và lái thử cho kinh doanh ô tô hay không. Thuộc các trường hợp đó thì được khấu trừ đầy đủ; không thuộc thì xe chở người từ 9 chỗ trở xuống có giá trên 1,6 tỷ đồng chỉ được khấu trừ phần tương ứng 1,6 tỷ đồng.",
        "note": "Đã bỏ chi tiết 'để sếp đi lại' khỏi câu hỏi (làm lộ mục đích) và thêm ngoại lệ xe làm mẫu, lái thử vào đáp án.",
    },
}


def new_row(
    slot,
    category,
    query,
    tax_types,
    expected,
    reference_answer,
    *,
    as_of=TODAY,
    secondary=(),
    clarification=False,
    pair_id=None,
    note="",
):
    return {
        "slot": slot,
        "category": category,
        "query": query,
        "tax_types": tax_types,
        "as_of_date": as_of,
        "expected": expected,
        "secondary": list(secondary),
        "needs_clarification": clarification,
        "reference_answer": reference_answer,
        "pair_id": pair_id,
        "note": note,
    }


HAND = [
    # ---------------- single_clause (viết lại để đúng kỳ và đúng thuật ngữ)
    new_row(
        2,
        "single_clause",
        "Công ty mình vừa được gia hạn nộp tiền thuê đất năm 2026 theo chính sách gia hạn của Chính phủ. Sau đó mình rà lại và phải khai bổ sung làm tăng số tiền thuê đất của kỳ được gia hạn. Phần tăng thêm này có bị tính tiền chậm nộp trong thời gian gia hạn không?",
        ["TAX_ADMIN"],
        "rent_ext",
        "Không tính tiền chậm nộp trong khoảng thời gian được gia hạn đối với phần tăng thêm do khai bổ sung. Điều kiện: khai bổ sung và gửi cơ quan thuế trước khi hết thời hạn nộp được gia hạn thì phần tăng thêm cũng được gia hạn; khai bổ sung sau khi hết thời hạn gia hạn thì phần tăng thêm không được gia hạn.",
        secondary=["ext_supp"],
        note="NĐ 245/2026 dùng thuật ngữ 'tiền thuê đất' (khác thuế sử dụng đất). Điều kiện về thời điểm khai bổ sung nằm ở Điều 2 khoản 4.",
    ),
    new_row(
        15,
        "single_clause",
        "Năm 2026 hộ kinh doanh của tôi dự kiến có doanh thu khoảng 980 triệu đồng. Tôi có phải nộp thuế thu nhập cá nhân không?",
        ["HKD", "PIT"],
        "hkd_pit",
        "Không. Cá nhân kinh doanh có doanh thu năm từ 01 tỷ đồng trở xuống không phải nộp thuế TNCN (NĐ 68/2026 Điều 4, ngưỡng 500 triệu đã được NĐ 141/2026 sửa thành 01 tỷ). 980 triệu nằm dưới ngưỡng.",
        secondary=["hkd_141"],
        note="Thay cho câu 480 triệu của bản trước: 'năm ngoái' (2025) khi đó áp dụng ngưỡng 100 triệu của TT 40/2021 nên kết luận khác.",
    ),
    # ---------------- multi_hop (cần ghép căn cứ từ hai nơi)
    new_row(
        25,
        "multi_hop",
        "Công ty TNHH của tôi hoạt động đủ 12 tháng năm 2025, có tổng doanh thu khoảng 900 triệu đồng; không phải công ty con và không có quan hệ liên kết. Năm 2026 công ty có phải nộp thuế thu nhập doanh nghiệp không? Quý I tôi đã tạm nộp thì xử lý thế nào?",
        ["CIT"],
        "cit_141",
        "Công ty được miễn thuế TNDN năm 2026 vì tổng doanh thu năm trước liền kề từ 01 tỷ đồng trở xuống và không thuộc trường hợp công ty con hoặc công ty có quan hệ liên kết bị loại trừ. Vì đã tạm nộp quý I/2026, công ty không phải tạm nộp các quý tiếp theo và được bù trừ hoặc hoàn trả số nộp thừa.",
        secondary=["cit_141_transition"],
        note="Hai Điều trong cùng NĐ 141/2026: Điều 2 (điều kiện miễn) và Điều 4 khoản 2 (chuyển tiếp). Câu hỏi đã nêu hoạt động đủ 12 tháng năm 2025, không phải công ty con và không có quan hệ liên kết. Văn bản gốc NĐ 320/2025 không có trong kho.",
    ),
    new_row(
        26,
        "multi_hop",
        "Công ty tôi là doanh nghiệp siêu nhỏ, nghe nói năm nay được gia hạn nộp thuế GTGT. Tiền thuế GTGT quý III/2026 được lùi đến ngày nào, và tôi phải gửi giấy đề nghị gia hạn chậm nhất khi nào?",
        ["VAT", "TAX_ADMIN"],
        "ext_time",
        "Thuế GTGT kỳ quý III/2026 được gia hạn chậm nhất đến ngày 30/12/2026. Văn bản đề nghị gia hạn gửi lần đầu cùng hồ sơ khai thuế, chậm nhất ngày 02/11/2026; gửi sau ngày này thì không được gia hạn. Doanh nghiệp nhỏ và siêu nhỏ thuộc đối tượng áp dụng.",
        secondary=["ext_proc", "ext_late", "ext_scope"],
        note="Thời hạn nằm ở Điều 2, thủ tục và hạn gửi đề nghị nằm ở Điều 3; đối tượng ở Điều 1.",
    ),
    new_row(
        27,
        "multi_hop",
        "Công ty tôi tự rà soát thấy kỳ khai thuế GTGT của 3 năm trước khai sai căn cứ tính thuế dẫn đến thiếu thuế, nhưng các nghiệp vụ đã ghi đầy đủ trên sổ kế toán. Cơ quan thuế chưa phát hiện và chưa có quyết định kiểm tra nào. Giờ khai bổ sung và nộp đủ thuế thiếu thì có được không, có bị phạt không, và có phải nộp tiền chậm nộp không?",
        ["TAX_ADMIN"],
        "amend_new",
        "Được khai bổ sung trong thời hạn 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ sai sót, trước khi cơ quan thanh tra, kiểm tra công bố quyết định. Hành vi khai sai căn cứ tính thuế mà nghiệp vụ đã ghi nhận đầy đủ trên sổ kế toán (Điều 45 khoản 2) không bị xử phạt nếu đã khai bổ sung và tự nộp đủ thuế trước khi cơ quan thuế công bố quyết định kiểm tra, hoặc trước khi cơ quan thuế hay cơ quan có thẩm quyền khác phát hiện. Công ty vẫn phải nộp tiền chậm nộp trên số thuế tăng thêm do khai bổ sung (Điều 16 khoản 1 điểm b và e).",
        secondary=["penalty_new", "wrong_def", "late_pay"],
        note="Kết luận 'không bị phạt' chỉ đúng với hành vi khai sai theo Điều 45 khoản 2; sót doanh thu chưa ghi sổ có thể thuộc nhóm hành vi khác.",
    ),
    new_row(
        28,
        "multi_hop",
        "Hộ kinh doanh của tôi bán tạp hóa (hàng hóa chịu thuế GTGT), năm 2026 dự kiến doanh thu khoảng 2 tỷ đồng. Tôi có phải nộp thuế GTGT không, và kê khai theo tháng hay theo quý?",
        ["HKD", "VAT"],
        "hkd_new",
        "Có. Doanh thu năm trên ngưỡng 01 tỷ đồng (sau khi NĐ 141/2026 sửa 500 triệu thành 01 tỷ) thì thuộc đối tượng chịu thuế GTGT, tính trực tiếp bằng tỷ lệ % nhân doanh thu. Doanh thu năm từ 50 tỷ đồng trở xuống thì khai và nộp thuế GTGT theo quý.",
        secondary=["hkd_quarter", "hkd_141"],
        note="Đã cố định ngành tạp hóa vì hàng hóa, dịch vụ thuộc Điều 5 Luật GTGT (ví dụ dạy học) vẫn không chịu thuế dù doanh thu lớn.",
    ),
    # ---------------- temporal_validity (cùng một chủ đề, hai mốc thời gian, đáp án khác nhau)
    new_row(
        29,
        "temporal_validity",
        "Công ty tôi là doanh nghiệp siêu nhỏ. Cơ quan thuế vừa kiểm tra và kết luận sổ kế toán quý I năm 2026 của công ty không đầy đủ, không hợp pháp. Cơ quan thuế có thể ấn định số thuế phải nộp theo tỷ lệ trên doanh thu không?",
        ["TAX_ADMIN"],
        "audit_old",
        "Có. Luật Quản lý thuế 38/2019 Điều 50 khoản 4: người nộp thuế có quy mô doanh thu tối đa bằng mức cao nhất của doanh nghiệp siêu nhỏ, qua kiểm tra bị phát hiện sổ kế toán, hóa đơn, chứng từ không đầy đủ, không hợp pháp hoặc kê khai không đúng thực tế thì bị ấn định số tiền thuế theo tỷ lệ trên doanh thu.",
        as_of="2026-05-15",
        secondary=["audit_new"],
        pair_id="T4",
        note="Cặp T4: luật cũ gắn với quy mô doanh nghiệp siêu nhỏ; luật mới (từ 01/07/2026) gắn với phương pháp nộp thuế. Kỳ quý I/2026 đã kết thúc tại mốc 15/05/2026.",
    ),
    new_row(
        30,
        "temporal_validity",
        "Công ty tôi là doanh nghiệp siêu nhỏ. Cơ quan thuế vừa kiểm tra và kết luận sổ kế toán quý III năm 2026 của công ty không đầy đủ, không hợp pháp. Cơ quan thuế có thể ấn định số thuế phải nộp theo tỷ lệ trên doanh thu không?",
        ["TAX_ADMIN"],
        "audit_new",
        "Có thể, tùy phương pháp nộp thuế của công ty. Luật 108/2025 Điều 24 khoản 2 cho phép ấn định thuế khi không phản ánh đầy đủ, trung thực số liệu trên sổ kế toán. NĐ 252/2026 Điều 36 khoản 2 điểm b: ấn định theo tỷ lệ trên doanh thu áp dụng với người nộp thuế GTGT theo phương pháp tính trực tiếp, TNCN theo thuế suất nhân doanh thu, hoặc TNDN theo tỷ lệ % trên doanh thu; trường hợp khác thì ấn định từng yếu tố. Các điều này không nhắc điều kiện quy mô doanh nghiệp siêu nhỏ như luật cũ.",
        as_of=TODAY,
        secondary=["audit_252", "audit_old"],
        pair_id="T4",
        note="Kỳ quý III/2026 đã kết thúc (30/09/2026) tại mốc 16/10/2026.",
    ),
    new_row(
        31,
        "temporal_validity",
        "Năm 2025 cửa hàng tạp hóa của tôi bán được khoảng 800 triệu đồng. Tôi có phải nộp thuế GTGT không?",
        ["HKD", "VAT"],
        "hkd_old",
        "Có. Theo Thông tư 40/2021, hộ kinh doanh có doanh thu năm từ 100 triệu đồng trở xuống mới không phải nộp thuế GTGT và TNCN; 800 triệu vượt ngưỡng nên phải nộp.",
        as_of="2025-12-01",
        secondary=["hkd_new"],
        pair_id="T1",
        note="Cặp T1: ngưỡng 100 triệu (TT 40/2021, hiệu lực đến 05/03/2026) so với 01 tỷ (NĐ 68/2026 + NĐ 141/2026).",
    ),
    new_row(
        32,
        "temporal_validity",
        "Năm 2026 cửa hàng tạp hóa của tôi dự kiến bán được khoảng 800 triệu đồng. Tôi có phải nộp thuế GTGT không?",
        ["HKD", "VAT"],
        "hkd_new",
        "Không. Hộ kinh doanh có doanh thu năm từ 01 tỷ đồng trở xuống thuộc đối tượng không chịu thuế GTGT (NĐ 68/2026 Điều 3, ngưỡng 500 triệu đã được NĐ 141/2026 sửa thành 01 tỷ). 800 triệu nằm dưới ngưỡng.",
        as_of=TODAY,
        secondary=["hkd_141", "hkd_old"],
        pair_id="T1",
    ),
    new_row(
        33,
        "temporal_validity",
        "Công ty kế toán của tôi vừa nhận khoản tiền khách tạm ứng để bảo đảm thực hiện hợp đồng dịch vụ tư vấn thuế (đây là khoản tạm ứng theo hợp đồng, không phải tiền đặt cọc theo Bộ luật Dân sự). Tôi có phải xuất hóa đơn ngay lúc nhận khoản này không?",
        ["INVOICE"],
        "inv_old",
        "Không. Theo NĐ 123/2020 Điều 9 khoản 2, thu tiền đặt cọc hoặc tạm ứng để đảm bảo thực hiện hợp đồng dịch vụ kế toán, kiểm toán, tư vấn tài chính, thuế... được loại trừ khỏi trường hợp lập hóa đơn tại thời điểm thu tiền; hóa đơn lập khi hoàn thành dịch vụ.",
        as_of="2025-03-01",
        secondary=["inv_new"],
        pair_id="T2",
        note="Cặp T2: NĐ 123/2020 (đến 01/07/2026) loại trừ cả tạm ứng; NĐ 254/2026 chỉ loại trừ đặt cọc theo Bộ luật Dân sự. Việc khoản tiền là tạm ứng hay đặt cọc căn cứ thỏa thuận thực tế trong hợp đồng, không chỉ theo tên gọi.",
    ),
    new_row(
        34,
        "temporal_validity",
        "Công ty kế toán của tôi vừa nhận khoản tiền khách tạm ứng để bảo đảm thực hiện hợp đồng dịch vụ tư vấn thuế (đây là khoản tạm ứng theo hợp đồng, không phải tiền đặt cọc theo Bộ luật Dân sự). Tôi có phải xuất hóa đơn ngay lúc nhận khoản này không?",
        ["INVOICE"],
        "inv_new",
        "Có. Theo NĐ 254/2026 Điều 9 khoản 2, khi thu tiền trước hoặc trong lúc cung cấp dịch vụ thì lập hóa đơn tại thời điểm thu tiền; chỉ riêng tiền đặt cọc theo Bộ luật Dân sự để bảo đảm thực hiện hợp đồng mới được loại trừ, khoản tạm ứng không phải đặt cọc thì không được loại trừ.",
        as_of=TODAY,
        secondary=["inv_old"],
        pair_id="T2",
    ),
    new_row(
        35,
        "temporal_validity",
        "Kỳ khai thuế GTGT cách đây 7 năm của công ty tôi bị sót doanh thu, cơ quan thuế chưa có quyết định thanh tra hay kiểm tra nào. Bây giờ công ty còn được khai bổ sung không?",
        ["TAX_ADMIN", "VAT"],
        "amend_old",
        "Được. Luật Quản lý thuế 38/2019 cho phép khai bổ sung trong 10 năm kể từ ngày hết hạn nộp hồ sơ của kỳ sai sót, trước khi cơ quan thuế công bố quyết định thanh tra, kiểm tra; 7 năm vẫn trong hạn.",
        as_of="2025-12-01",
        secondary=["amend_new"],
        pair_id="T3",
        note="Cặp T3: thời hạn khai bổ sung 10 năm (Luật 38/2019) đổi thành 05 năm (Luật 108/2025, hiệu lực 01/07/2026).",
    ),
    new_row(
        36,
        "temporal_validity",
        "Kỳ khai thuế GTGT cách đây 7 năm của công ty tôi bị sót doanh thu, cơ quan thuế chưa có quyết định thanh tra hay kiểm tra nào. Bây giờ công ty còn được khai bổ sung không?",
        ["TAX_ADMIN", "VAT"],
        "amend_new",
        "Không được khai bổ sung vì đã quá thời hạn 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ có sai sót. Tuy nhiên, công ty được bổ sung hồ sơ giải trình với cơ quan thuế theo khoản 8 Điều 12 NĐ 252/2026. Hết hạn khai bổ sung không đồng nghĩa hết nghĩa vụ thuế: theo khoản 7–8 Điều 44 Luật 108/2025, dù quá thời hiệu xử phạt, khi phát hiện vi phạm vẫn phải nộp đủ thuế thiếu và tiền chậm nộp trong phạm vi 10 năm trở về trước kể từ ngày phát hiện. Không thể chỉ dựa vào việc kỳ thuế cách đây 7 năm để kết luận đã hết thời hiệu xử phạt; thời điểm tính thời hiệu được xác định theo pháp luật về xử lý vi phạm hành chính.",
        as_of=TODAY,
        secondary=["amend_old", "amend_explanation", "penalty_limitation"],
        pair_id="T3",
        note="Đã kiểm tra chuyển tiếp tại Luật 108 Điều 53, NĐ 252 Điều 75 và TT 89 Điều 100: không có quy định giữ hạn khai bổ sung 10 năm cho tình huống này. Quyền bổ sung hồ sơ giải trình khi quá 05 năm căn cứ NĐ 252 Điều 12 khoản 8, khác khoản 4 dành cho kỳ đã thanh tra, kiểm tra. Luật 108 Điều 44 khoản 7–8 quy định thời hiệu xử phạt và nghĩa vụ nộp thuế, tiền chậm nộp khi quá thời hiệu; không dùng điều này làm hướng dẫn thủ tục tự nộp. Các khoản cần viện dẫn nằm trong chunk Điều 12 khoản 7–10 và Điều 44 khoản 5–10.",
    ),
    # ---------------- ambiguous (thiếu biến số quyết định điều luật)
    new_row(
        47,
        "ambiguous",
        "Tôi mở quán cà phê theo hình thức hộ kinh doanh. Vậy tôi có phải nộp thuế GTGT không?",
        ["HKD", "VAT"],
        "hkd_new",
        "Cần hỏi lại doanh thu năm của hộ kinh doanh. Từ 01 tỷ đồng trở xuống thì không chịu thuế GTGT; trên 01 tỷ đồng thì chịu thuế GTGT, tính bằng tỷ lệ % nhân doanh thu.",
        secondary=["hkd_141"],
        clarification=True,
        note="Biến số thiếu: doanh thu năm so với ngưỡng 01 tỷ (NĐ 68/2026 Điều 3 đã sửa bởi NĐ 141/2026).",
    ),
    new_row(
        48,
        "ambiguous",
        "Công ty TNHH của tôi là doanh nghiệp nhỏ, vừa được cấp Giấy chứng nhận đăng ký doanh nghiệp lần đầu hồi đầu năm 2025. Công ty tôi có được miễn thuế thu nhập doanh nghiệp không?",
        ["CIT"],
        "sme_new",
        "Cần hỏi lại: (1) công ty có thuộc trường hợp loại trừ không: thành lập mới do sáp nhập, hợp nhất, chia, tách, chuyển đổi chủ sở hữu hoặc loại hình; hoặc người đại diện theo pháp luật, thành viên hợp danh hay người góp vốn cao nhất từng giữ vai trò tương tự ở doanh nghiệp đang hoạt động hoặc mới giải thể chưa đủ 12 tháng. (2) Nếu không thuộc diện loại trừ thì doanh nghiệp nhỏ và vừa đăng ký lần đầu được miễn thuế TNDN 03 năm liên tục kể từ năm đầu được cấp Giấy chứng nhận; nếu đồng thời đủ điều kiện miễn theo NĐ 141/2026 (doanh thu năm trước liền kề từ 01 tỷ đồng trở xuống, không phải công ty con hoặc liên kết) thì được chọn ưu đãi có lợi nhất.",
        secondary=["cit_141"],
        clarification=True,
        note="Đã đổi sang đích NĐ 20/2026 Điều 7 khoản 3 (hướng dẫn NQ 198/2025); NĐ 141/2026 là chính sách thứ hai nên đưa vào nguồn phụ.",
    ),
    new_row(
        49,
        "ambiguous",
        "Công ty tôi có được gia hạn nộp thuế GTGT năm 2026 không?",
        ["VAT", "TAX_ADMIN"],
        "ext_scope",
        "Cần hỏi lại: công ty hoạt động trong ngành kinh tế thuộc Phụ lục I của NĐ 245/2026 hay là doanh nghiệp nhỏ hoặc siêu nhỏ, và kỳ tính thuế nào (tháng 5 đến tháng 9/2026, quý II, quý III). Thuộc đối tượng thì được gia hạn tối đa 05 tháng; phải gửi văn bản đề nghị gia hạn chậm nhất ngày 02/11/2026.",
        secondary=["ext_time", "ext_late"],
        clarification=True,
        note="Biến số thiếu: ngành hoặc quy mô doanh nghiệp, và kỳ tính thuế.",
    ),
    new_row(
        50,
        "ambiguous",
        "Hộ kinh doanh của tôi nộp thừa thuế thu nhập cá nhân của kỳ tính thuế quý III năm 2026, giờ muốn xin hoàn thì phải dùng tờ khai mẫu nào?",
        ["PIT", "HKD"],
        "refund_18",
        "Cần hỏi lại hộ kinh doanh đang nộp thuế TNCN theo phương pháp nào. Theo thuế suất nhân doanh thu tính thuế: Mẫu số 01/TKN-CNKD. Theo thu nhập tính thuế nhân thuế suất: Mẫu số 02/CNKD-TNCN-QTT (tên mẫu này đã được Thông tư 50/2026 sửa).",
        secondary=["refund_50"],
        clarification=True,
        note="Đã đổi 'năm ngoái' thành kỳ quý III/2026 (sau 01/07/2026) để tránh phần chuyển tiếp của TT 89/2026 Điều 100 khoản 1 và 5 (chỉ áp dụng cho kỳ tính thuế trước 01/07/2026). TT 89/2026 Điều 99 khoản 3 không bãi bỏ TT 18/2026; Điều 46 của TT 89 chỉ về hoàn thuế GTGT và TTĐB. CHƯA xử lý trường hợp kỳ thuế 2025 theo TT 40/2021 cùng phần chuyển tiếp.",
    ),
]

# multi_hop 033 is kept but corrected (reference answer and secondary document)
FIXED_033 = {
    "category": "multi_hop",
    "expected": "pen_310",
    "secondary": ["pen_125"],
    "reference_answer": "Đúng. NĐ 125/2020 Điều 31 từng phạt 4–8 triệu đồng đối với cung cấp phần mềm hóa đơn tự in hoặc phần mềm hóa đơn điện tử không đảm bảo nguyên tắc. NĐ 310/2025 (hiệu lực từ 16/01/2026) sửa Điều 31 chỉ còn phạt hành vi cung cấp giải pháp khởi tạo, kết nối, truyền, nhận, lưu trữ, xử lý dữ liệu hóa đơn điện tử không đảm bảo nguyên tắc; không còn nêu riêng phần mềm hóa đơn tự in.",
}


def in_force(info: dict, as_of: date) -> bool:
    for start, end in ((info["df"], info["dt"]), (info["cf"], info["ct"])):
        if (start and as_of < start) or (end and as_of >= end):
            return False
    return True


async def main() -> None:
    candidates = {
        json.loads(line)["id"]: json.loads(line)
        for line in (HERE / "golden_candidates.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    }
    async with get_session_factory()() as session:

        async def chunk(key: str) -> dict:
            doc, path = SRC[key]
            row = (
                await session.execute(
                    text(
                        "SELECT c.id::text AS id, c.content, c.effective_from AS cf, c.effective_to AS ct, d.effective_from AS df, d.effective_to AS dt "
                        "FROM legal_chunks c JOIN legal_documents d ON d.id = c.document_id "
                        "WHERE d.document_number = :d AND c.structure_path = :p AND c.level = 'khoan' AND c.status = 'active'"
                    ),
                    {"d": doc, "p": path},
                )
            ).first()
            if row is None:
                raise SystemExit(f"Không tìm thấy chunk {doc} · {path}")
            return {"doc": doc, "path": path, **row._mapping}

        async def chunk_window(chunk_id: str) -> dict:
            row = (
                await session.execute(
                    text(
                        "SELECT c.effective_from AS cf, c.effective_to AS ct, d.effective_from AS df, d.effective_to AS dt "
                        "FROM legal_chunks c JOIN legal_documents d ON d.id = c.document_id WHERE c.id = CAST(:i AS uuid)"
                    ),
                    {"i": chunk_id},
                )
            ).first()
            return dict(row._mapping)

        out: list[dict] = []
        for cid, slot in KEEP.items():
            row = dict(candidates[f"gqa_{cid:03d}"])
            row.update(OVERRIDES.get(cid, {}))
            row["origin"] = f"golden_candidates.gqa_{cid:03d}"
            row["slot"] = slot
            if not row["must_refuse"]:
                info = await chunk_window(row["source_chunk_ids"][0])
                if not in_force(info, date.fromisoformat(row["as_of_date"])):
                    raise SystemExit(f"Chunk đích của gqa_{cid:03d} không có hiệu lực tại {row['as_of_date']}")
            out.append(row)
        # multi_hop 033, fixed
        base = dict(candidates["gqa_033"])
        base.update({k: v for k, v in FIXED_033.items() if k not in ("expected", "secondary")})
        e, s = await chunk(FIXED_033["expected"]), [await chunk(k) for k in FIXED_033["secondary"]]
        base.update(
            expected_doc=e["doc"],
            expected_path=e["path"],
            secondary_docs=[x["doc"] for x in s],
            secondary_paths=[x["path"] for x in s],
            source_chunk_ids=[e["id"], *[x["id"] for x in s]],
            source_excerpt=" ".join(e["content"].split())[:600],
            origin="golden_candidates.gqa_033 (sửa)",
            slot=24,
        )
        out.append(base)

        for item in HAND:
            as_of = date.fromisoformat(item["as_of_date"])
            e = await chunk(item["expected"])
            s = [await chunk(k) for k in item["secondary"]]
            if not in_force(e, as_of):
                raise SystemExit(f"Chunk đích {e['doc']} · {e['path']} không có hiệu lực tại {as_of}")
            out.append(
                {
                    "slot": item["slot"],
                    "category": item["category"],
                    "query": item["query"],
                    "tax_types": item["tax_types"],
                    "as_of_date": item["as_of_date"],
                    "expected_doc": e["doc"],
                    "expected_path": e["path"],
                    "secondary_docs": [x["doc"] for x in s],
                    "secondary_paths": [x["path"] for x in s],
                    "must_refuse": False,
                    "needs_clarification": item["needs_clarification"],
                    "reference_answer": item["reference_answer"],
                    "source_excerpt": " ".join(e["content"].split())[:600],
                    "source_chunk_ids": [e["id"], *[x["id"] for x in s]],
                    "pair_id": item["pair_id"],
                    "note": item["note"],
                    "origin": "viết tay từ chunk trong DB",
                }
            )

    slots = sorted(r["slot"] for r in out)
    if slots != list(range(1, 51)):
        raise SystemExit(f"Số thứ tự không đủ 1..50: {slots}")
    out.sort(key=lambda r: r["slot"])
    final = []
    for row in out:
        record = {"id": f"gqa_{row['slot']:03d}", **{k: v for k, v in row.items() if k not in ("id", "screen", "slot")}}
        record.setdefault("pair_id", None)
        final.append(record)
    (HERE / "golden_qa_proposed.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in final) + "\n", encoding="utf-8"
    )

    counts: dict[str, int] = {}
    for r in final:
        counts[r["category"]] = counts.get(r["category"], 0) + 1
    lines = [
        "# Bộ câu hỏi vàng đề xuất (50 câu)",
        "",
        "Ghép từ các câu bản nháp đã chấm ✅ và các câu viết tay từ chunk thật. Chunk đích đã được kiểm tra còn hiệu lực tại `as_of_date`.",
        f"Phân bố: {json.dumps(counts, ensure_ascii=False)} (tổng {len(final)}).",
        "",
    ]
    for r in final:
        lines += [
            f"### {r['id']} · {r['category']}" + (f" · cặp {r['pair_id']}" if r.get("pair_id") else ""),
            f"- **Câu hỏi:** {r['query']}",
            f"- **Mốc ngày:** {r['as_of_date']}  ·  **Loại thuế:** {', '.join(r['tax_types']) or '—'}",
            f"- **Đích:** {r['expected_doc'] or '—'} · {r['expected_path'] or '—'}",
        ]
        if r.get("secondary_docs"):
            pairs = [
                f"{d} · {p}"
                for d, p in zip(
                    r["secondary_docs"], r.get("secondary_paths") or [""] * len(r["secondary_docs"]), strict=False
                )
            ]
            lines.append(f"- **Nguồn phụ:** {'; '.join(pairs)}")
        lines.append(f"- **must_refuse:** {r['must_refuse']}  ·  **needs_clarification:** {r['needs_clarification']}")
        lines.append(f"- **Đáp án tham chiếu:** {r['reference_answer']}")
        if r.get("note"):
            lines.append(f"- **Ghi chú:** {r['note']}")
        lines += [f"- **Nguồn gốc:** {r['origin']}", ""]
    (HERE / "GOLDEN_PROPOSED_REVIEW.md").write_text("\n".join(lines), encoding="utf-8")
    print("Phân bố:", json.dumps(counts, ensure_ascii=False), "tổng", len(final))


if __name__ == "__main__":
    asyncio.run(main())
