# ruff: noqa: E501  (Vietnamese question and answer text)
"""Assemble the proposed 50-question golden set from reviewed candidates plus hand-written questions.

    uv run python -m tests.eval.build_golden_proposed

Inputs: golden_candidates.jsonl (LLM drafts) and manual_screening.json (read-through verdicts).
The weak groups (multi_hop, temporal_validity, ambiguous) are replaced or extended by questions written by hand
from real chunks in the `ai` database. Every expected chunk is looked up by (document number, structure path), and
the build FAILS if a chunk is missing or not in force at the row's `as_of_date`.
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
    "inv_old": ("123/2020/NĐ-CP", "Điều 9 > Khoản 1–3"),
    "inv_new": ("254/2026/NĐ-CP", "Điều 9 > Khoản 1–3"),
    "amend_old": ("38/2019/QH14", "Điều 47 > Khoản 1–5"),
    "amend_new": ("108/2025/QH15", "Điều 12 > Khoản 5 > Điểm a–d"),
    "penalty_new": ("108/2025/QH15", "Điều 44 > Khoản 1–2"),
    "cit_141": ("141/2026/NĐ-CP", "Điều 2"),
    "cit_141_transition": ("141/2026/NĐ-CP", "Điều 4 > Khoản 1–3"),
    "ext_scope": ("245/2026/NĐ-CP", "Điều 1 > Khoản 1–2"),
    "ext_time": ("245/2026/NĐ-CP", "Điều 2 > Khoản 1–2"),
    "ext_proc": ("245/2026/NĐ-CP", "Điều 3 > Khoản 1–2"),
    "ext_late": ("245/2026/NĐ-CP", "Điều 3 > Khoản 3–5"),
    "refund_18": ("18/2026/TT-BTC", "Điều 5 > Khoản 1–2"),
    "refund_50": ("50/2026/TT-BTC", "Điều 2"),
    "pen_125": ("125/2020/NĐ-CP", "Điều 31 > Khoản 1–2"),
    "pen_310": ("310/2025/NĐ-CP", "Điều 1 > Khoản 18"),
}

# ids (in golden_candidates.jsonl) kept as they are, per category, in the order proposed
KEEP = {
    "single_clause": [1, 5, 6, 8, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21, 24, 26, 28, 30, 31, 32],  # 20
    "multi_hop": [36, 40, 42],
    "temporal_validity": [54, 55],
    "out_of_scope_easy": [58, 59, 60, 63],
    "out_of_scope_hard": [64, 65, 67, 68],
    "ambiguous": [72, 77],
}
OVERRIDES = {
    5: {"tax_types": ["TAX_ADMIN"]},
    24: {"note": "Từ 01/01/2026 NĐ 141/2026 nâng ngưỡng 500 triệu thành 1 tỷ; kết luận với 480 triệu không đổi."},
}


def new_row(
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
    # ---------------- multi_hop (cần ghép căn cứ từ hai nơi)
    new_row(
        "multi_hop",
        "Công ty TNHH của tôi năm 2025 có tổng doanh thu khoảng 900 triệu đồng. Năm 2026 công ty có phải nộp thuế thu nhập doanh nghiệp không? Quý I vừa rồi tôi đã lỡ tạm nộp rồi thì xử lý thế nào?",
        ["CIT"],
        "cit_141",
        "Doanh nghiệp có tổng doanh thu năm trước liền kề từ 01 tỷ đồng trở xuống được miễn thuế TNDN (trừ công ty con hoặc công ty liên kết với doanh nghiệp không đủ điều kiện miễn thuế). Vì đã tạm nộp quý I/2026, công ty không phải tạm nộp các quý tiếp theo và được bù trừ hoặc hoàn trả số nộp thừa.",
        secondary=["cit_141_transition"],
        note="Hai Điều trong cùng NĐ 141/2026: Điều 2 (điều kiện miễn) và Điều 4 khoản 2 (chuyển tiếp). Văn bản gốc NĐ 320/2025 không có trong kho.",
    ),
    new_row(
        "multi_hop",
        "Công ty tôi là doanh nghiệp siêu nhỏ, nghe nói năm nay được gia hạn nộp thuế GTGT. Tiền thuế GTGT quý III/2026 được lùi đến ngày nào, và tôi phải gửi giấy đề nghị gia hạn chậm nhất khi nào?",
        ["VAT", "TAX_ADMIN"],
        "ext_time",
        "Thuế GTGT kỳ quý III/2026 được gia hạn chậm nhất đến ngày 30/12/2026. Văn bản đề nghị gia hạn gửi lần đầu cùng hồ sơ khai thuế, chậm nhất ngày 02/11/2026; gửi sau ngày này thì không được gia hạn. Doanh nghiệp nhỏ và siêu nhỏ thuộc đối tượng áp dụng.",
        secondary=["ext_proc", "ext_late", "ext_scope"],
        note="Thời hạn nằm ở Điều 2, thủ tục và hạn gửi đề nghị nằm ở Điều 3; đối tượng ở Điều 1.",
    ),
    new_row(
        "multi_hop",
        "Công ty tôi tự rà soát thấy kỳ khai thuế GTGT của 3 năm trước bị sót doanh thu, cơ quan thuế chưa có quyết định kiểm tra nào. Giờ khai bổ sung và nộp đủ thuế còn thiếu thì có được không, và có bị phạt không?",
        ["TAX_ADMIN"],
        "amend_new",
        "Được khai bổ sung trong thời hạn 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ sai sót, trước khi cơ quan thuế công bố quyết định thanh tra, kiểm tra. Nếu đã khai bổ sung và tự nộp đủ số thuế phải nộp trước thời điểm đó thì không bị xử phạt vi phạm hành chính về quản lý thuế.",
        secondary=["penalty_new"],
        note="Điều 12 khoản 5 (thời hạn khai bổ sung) kết hợp Điều 44 khoản 2 (không xử phạt) của Luật Quản lý thuế 108/2025.",
    ),
    new_row(
        "multi_hop",
        "Hộ kinh doanh của tôi năm 2026 dự kiến doanh thu khoảng 2 tỷ đồng. Tôi có phải nộp thuế GTGT không, và kê khai theo tháng hay theo quý?",
        ["HKD", "VAT"],
        "hkd_new",
        "Có. Doanh thu năm trên ngưỡng 01 tỷ đồng (sau khi NĐ 141/2026 sửa 500 triệu thành 01 tỷ) thì thuộc đối tượng chịu thuế GTGT, tính trực tiếp bằng tỷ lệ % nhân doanh thu. Doanh thu năm từ 50 tỷ đồng trở xuống thì khai và nộp thuế GTGT theo quý.",
        secondary=["hkd_quarter", "hkd_141"],
        note="Ngưỡng nằm ở NĐ 68/2026 Điều 3 nhưng đã bị NĐ 141/2026 sửa; cách kê khai nằm ở Điều 10.",
    ),
    # ---------------- temporal_validity (cùng một chủ đề, hai mốc thời gian, đáp án khác nhau)
    new_row(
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
        "temporal_validity",
        "Công ty kế toán của tôi vừa nhận khoản tiền tạm ứng của khách trước khi làm dịch vụ tư vấn thuế. Tôi có phải xuất hóa đơn ngay lúc nhận khoản tạm ứng này không?",
        ["INVOICE"],
        "inv_old",
        "Không. Theo NĐ 123/2020, thu tiền đặt cọc hoặc tạm ứng để đảm bảo thực hiện hợp đồng dịch vụ kế toán, kiểm toán, tư vấn tài chính, thuế... được loại trừ khỏi trường hợp lập hóa đơn tại thời điểm thu tiền; hóa đơn lập khi hoàn thành dịch vụ.",
        as_of="2025-03-01",
        secondary=["inv_new"],
        pair_id="T2",
        note="Cặp T2: NĐ 123/2020 (đến 01/07/2026) liệt kê các dịch vụ được loại trừ cả tạm ứng; NĐ 254/2026 chỉ loại trừ đặt cọc theo Bộ luật Dân sự.",
    ),
    new_row(
        "temporal_validity",
        "Công ty kế toán của tôi vừa nhận khoản tiền tạm ứng của khách trước khi làm dịch vụ tư vấn thuế. Tôi có phải xuất hóa đơn ngay lúc nhận khoản tạm ứng này không?",
        ["INVOICE"],
        "inv_new",
        "Có, nếu khoản này chỉ là tạm ứng: khi thu tiền trước hoặc trong lúc cung cấp dịch vụ thì lập hóa đơn tại thời điểm thu tiền. Chỉ riêng tiền đặt cọc theo Bộ luật Dân sự để bảo đảm thực hiện hợp đồng mới được loại trừ.",
        as_of=TODAY,
        secondary=["inv_old"],
        pair_id="T2",
    ),
    new_row(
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
        "temporal_validity",
        "Kỳ khai thuế GTGT cách đây 7 năm của công ty tôi bị sót doanh thu, cơ quan thuế chưa có quyết định thanh tra hay kiểm tra nào. Bây giờ công ty còn được khai bổ sung không?",
        ["TAX_ADMIN", "VAT"],
        "amend_new",
        "Không còn được khai bổ sung theo quy định này, vì Luật Quản lý thuế 108/2025 chỉ cho khai bổ sung trong 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ có sai sót; 7 năm đã quá hạn.",
        as_of=TODAY,
        secondary=["amend_old"],
        pair_id="T3",
        note="Chưa kiểm tra điều khoản chuyển tiếp của văn bản hướng dẫn Luật 108/2025 (NĐ 252/2026) cho các kỳ cũ; người duyệt nên xác minh.",
    ),
    # ---------------- ambiguous (thiếu biến số quyết định điều luật)
    new_row(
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
        "ambiguous",
        "Công ty TNHH của tôi mới thành lập đầu năm 2025. Nghe nói doanh nghiệp nhỏ được miễn thuế thu nhập doanh nghiệp, công ty tôi có được miễn không?",
        ["CIT"],
        "cit_141",
        "Cần hỏi lại: (1) tổng doanh thu năm trước liền kề (quy đổi theo 12 tháng nếu hoạt động chưa đủ năm) có từ 01 tỷ đồng trở xuống không; (2) công ty có phải công ty con hoặc có quan hệ liên kết với doanh nghiệp không đủ điều kiện miễn thuế không. Đủ điều kiện thì được miễn thuế TNDN.",
        clarification=True,
        note="Biến số thiếu: doanh thu năm trước liền kề và quan hệ liên kết (NĐ 141/2026 Điều 2).",
    ),
    new_row(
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
        "ambiguous",
        "Hộ kinh doanh của tôi nộp thừa thuế thu nhập cá nhân năm ngoái, giờ muốn xin hoàn thì phải dùng tờ khai mẫu nào?",
        ["PIT", "HKD"],
        "refund_18",
        "Cần hỏi lại hộ kinh doanh đang nộp thuế TNCN theo phương pháp nào. Theo thuế suất nhân doanh thu tính thuế: Mẫu số 01/TKN-CNKD. Theo thu nhập tính thuế nhân thuế suất: Mẫu số 02/CNKD-TNCN-QTT (tên mẫu này đã được Thông tư 50/2026 sửa).",
        secondary=["refund_50"],
        clarification=True,
        note="Thay cho gqa_070 của bản nháp: đích là Thông tư 18/2026 Điều 5, có Thông tư 50/2026 sửa khoản 2.",
    ),
]

# multi_hop 033 is kept but corrected (reference answer and secondary document)
FIXED_033 = {
    "category": "multi_hop",
    "expected": "pen_310",
    "secondary": ["pen_125"],
    "reference_answer": "Đúng. NĐ 125/2020 Điều 31 từng phạt 4–8 triệu đồng đối với cung cấp phần mềm hóa đơn tự in hoặc phần mềm hóa đơn điện tử không đảm bảo nguyên tắc. NĐ 310/2025 (hiệu lực từ 16/01/2026) sửa Điều 31 chỉ còn phạt hành vi cung cấp giải pháp khởi tạo, kết nối, truyền, nhận, lưu trữ, xử lý dữ liệu hóa đơn điện tử không đảm bảo nguyên tắc; không còn nêu riêng phần mềm hóa đơn tự in.",
}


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

        def in_force(info: dict, as_of: date) -> bool:
            for start, end in ((info["df"], info["dt"]), (info["cf"], info["ct"])):
                if (start and as_of < start) or (end and as_of >= end):
                    return False
            return True

        out: list[dict] = []
        for ids in KEEP.values():
            for cid in ids:
                row = dict(candidates[f"gqa_{cid:03d}"])
                row.update(OVERRIDES.get(cid, {}))
                row["origin"] = f"golden_candidates.gqa_{cid:03d}"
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

    order = ["single_clause", "multi_hop", "temporal_validity", "out_of_scope_easy", "out_of_scope_hard", "ambiguous"]
    out.sort(key=lambda r: (order.index(r["category"]), r.get("pair_id") or "", r["as_of_date"]))
    # keep the candidates' original relative order inside each category, but pairs adjacent
    final = []
    for number, row in enumerate(out, 1):
        record = {"id": f"gqa_{number:03d}", **{k: v for k, v in row.items() if k not in ("id", "screen")}}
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
        "Ghép từ các câu bản nháp đã chấm ✅ và các câu viết tay từ chunk thật. Chunk đích của câu viết tay đã được kiểm tra còn hiệu lực tại `as_of_date`.",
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
