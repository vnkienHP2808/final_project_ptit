# ruff: noqa: E501  (Vietnamese question and answer text)
"""Assemble the second golden set (50 questions) from the drafts of generate_golden_v2.py.

    python -m tests.eval.build_golden_v2             # golden_candidates_v2_proposed.jsonl + the page to review
    python -m tests.eval.build_golden_v2 --approve   # writes golden_v2.jsonl, once a person has approved the page

KEEP and EDITS record the reading of every draft against its source on 18/12/2026; DROPPED says why a draft was left out.
The build fails when a kept passage is missing or not in force on the day of the question.
"""

import argparse
import asyncio
import json
from collections import Counter
from datetime import date
from pathlib import Path

from sqlalchemy import text

from app.db import get_session_factory
from tests.eval.generate_golden_v2 import NOT_TAX, STALE, article

HERE = Path(__file__).parent
DRAFTS = HERE / "golden_candidates_v2.jsonl"
MIX = {"single_clause": 20, "multi_hop": 8, "temporal_validity": 8, "ambiguous": 6, "out_of_scope_easy": 4,
       "out_of_scope_hard": 4}
KEEP = {
    "single_clause": [1, 2, 4, 5, 7, 10, 11, 13, 16, 17, 18, 19, 20, 21, 23, 24, 25, 28, 57, 60],
    "multi_hop": [29, 30, 31, 32, 33, 34, 63, 64],
    "temporal_validity": [65, 66, 67, 68, 69, 70, 71, 72],  # consecutive rows are a pair
    "ambiguous": [50, 53, 55, 56, 73, 75],
    "out_of_scope_easy": [37, 38, 41, 42],
    "out_of_scope_hard": [43, 44, 47, 48],
}
# number: ({field: new text}, why)
EDITS = {
    5: ({"query": "Tôi làm chủ một hộ kinh doanh cửa hàng bán lẻ, nộp thuế GTGT theo tỷ lệ % trên doanh thu và thuế TNCN trên thu nhập tính thuế. Để theo dõi tình hình nhập, xuất và tồn kho của từng loại hàng hóa thì tôi cần mở loại sổ sách gì?"},
        "thêm cách nộp thuế: loại sổ phụ thuộc vào nó"),
    7: ({"reference_answer": "Cơ sở kinh doanh hàng hóa, dịch vụ không chịu thuế giá trị gia tăng thì không được khấu trừ và không được hoàn thuế giá trị gia tăng đầu vào của hàng hóa, dịch vụ đó, trừ trường hợp áp dụng thuế suất 0% theo Luật Thuế giá trị gia tăng."},
        "bỏ chữ \"ngoại lệ duy nhất\", văn bản không nói vậy"),
    17: ({"query": "Bên tôi có mua một số đồ dùng văn phòng và bên bán xuất hóa đơn điện tử từ máy tính tiền có kết nối với cơ quan thuế. Hóa đơn này không có chữ ký số thì có hợp lệ không, và khoản mua đó có được coi là có đủ hóa đơn khi tính thuế không?"},
         "bỏ cụm chữ trùng với prompt đang dùng"),
    20: ({"reference_answer": "Tiền lương, tiền công từ thực hiện nhiệm vụ khoa học, công nghệ và đổi mới sáng tạo được miễn thuế thu nhập cá nhân. Khoản được miễn là phần trả cho việc thực hiện nhiệm vụ đã được phê duyệt (nhiệm vụ dùng ngân sách nhà nước, hoặc nhiệm vụ do doanh nghiệp phê duyệt bằng kinh phí hợp pháp của mình) và công ty phải lưu hồ sơ chứng minh."},
         "thêm điều kiện ở khoản 2 Điều 35, bản nháp chỉ đọc khoản 1"),
    25: ({"query": "Công ty nhỏ của tôi đang theo chế độ kế toán doanh nghiệp nhỏ và vừa, có thuê một bên nhận ủy thác đứng ra nộp thuế hộ. Khi bên nhận ủy thác chuyển chứng từ về, kế toán bên tôi dựa vào đâu để ghi nhận số thuế phải nộp và ghi giảm nghĩa vụ thuế với Nhà nước?"},
         "nêu chế độ kế toán: đáp án theo Thông tư 133/2016"),
    34: ({"reference_answer": "Năm nào công ty không đáp ứng đủ điều kiện ưu đãi (các điều kiện tại điểm g, điểm h khoản 2 Điều 18 của Nghị định) thì năm đó không được hưởng ưu đãi thuế TNDN. Nếu đã tự kê khai hưởng ưu đãi mà thanh tra, kiểm tra kết luận không đủ điều kiện thì bị truy thu thuế, tính tiền chậm nộp và xử phạt về thuế."},
         "văn bản chỉ nêu điều kiện ở điểm g và h, bản nháp nói chung cho mọi điều kiện"),
    50: ({"query": "Hộ kinh doanh của tôi tháng này có cho khách hàng hưởng một khoản chiết khấu 10 triệu đồng. Cho tôi hỏi khoản chiết khấu này có phải tính vào doanh thu để tính thuế thu nhập cá nhân không?"},
         "nêu rõ hộ kinh doanh và loại thuế, để chỉ còn thiếu loại chiết khấu"),
    57: ({"query": "Bên em mới mở dịch vụ kinh doanh đặt cược thì giá tính thuế GTGT được xác định thế nào dựa trên tiền thu bán vé và số tiền đã trả thưởng cho khách?"},
         "nêu loại thuế"),
    66: ({"query": "Vào cuối tháng 8 năm 2026, công ty tôi có nhận quyết định kiểm tra thuế tại trụ sở, công ty không có giao dịch liên kết. Cho tôi hỏi thời hạn kiểm tra tối đa là bao nhiêu ngày và nếu cần thiết thì được gia hạn thêm tối đa bao lâu?"},
         "doanh nghiệp có giao dịch liên kết là 40 ngày"),
    67: ({"query": "Tôi có một hộ kinh doanh bán hàng. Vào tháng 5/2026, hộ của tôi có thuê đại lý thuế làm dịch vụ kế toán được không, biết đại lý đó có một người có chứng chỉ kế toán viên?"},
         "rút gọn, bớt chép văn bản"),
    68: ({"query": "Tôi có một hộ kinh doanh bán hàng. Vào tháng 8/2026, hộ của tôi có thuê đại lý thuế làm dịch vụ kế toán được không, biết đại lý đó có một người có chứng chỉ kế toán viên?"},
         "rút gọn, bớt chép văn bản"),
    69: ({"query": "Công ty tôi bán một đơn hàng cho khách vào ngày 17/11/2025 nhưng quên không xuất hóa đơn (thiếu 1 số hóa đơn). Với vi phạm này công ty bị phạt bao nhiêu tiền?"},
         "\"cửa hàng\" có thể là cá nhân, mức phạt khác tổ chức"),
    70: ({"query": "Công ty tôi bán một đơn hàng cho khách vào ngày 17/03/2026 nhưng quên không xuất hóa đơn (thiếu 1 số hóa đơn). Với vi phạm này công ty bị phạt bao nhiêu tiền?"},
         "\"cửa hàng\" có thể là cá nhân, mức phạt khác tổ chức"),
    71: ({"query": "Vào tháng 11/2025, công ty tôi xuất 5 số hóa đơn bán hàng sai thời điểm và việc này làm chậm nộp thuế. Với vi phạm như vậy thì mức phạt tiền là bao nhiêu?"},
         "nêu rõ vi phạm xảy ra trong tháng đó"),
    72: ({"query": "Vào tháng 3/2026, công ty tôi xuất 5 số hóa đơn bán hàng sai thời điểm và việc này làm chậm nộp thuế. Với vi phạm như vậy thì mức phạt tiền là bao nhiêu?"},
         "bản nháp chỉ nói bị phát hiện tháng 3/2026; mức phạt theo lúc vi phạm"),
    75: ({"query": "Hộ kinh doanh bán đồ gia dụng của tôi mở từ năm ngoái, gần đây bán được rất nhiều hàng. Tôi đã bắt buộc phải đăng ký dùng hóa đơn điện tử chưa và hạn chót là khi nào?",
          "reference_answer": "Cần hỏi lại doanh thu năm trước của hộ và doanh thu lũy kế từ đầu năm nay. Doanh thu năm trên 01 tỷ đồng thì bắt buộc dùng hóa đơn điện tử. Nếu năm trước chưa trên 01 tỷ đồng nhưng năm nay lũy kế trên 01 tỷ đồng thì phải đăng ký trong 30 ngày kể từ ngày cuối cùng của kỳ tính thuế có doanh thu lũy kế trên 01 tỷ đồng. Từ 01 tỷ đồng trở xuống thì không bắt buộc."},
         "đủ ba trường hợp theo Nghị định 141/2026"),
}
DROPPED = {
    3: "hỏi lại định nghĩa trong chế độ kế toán, không ai hỏi vậy",
    6: "Thông tư 92/2015 sửa Thông tư 156/2013, quy định gốc đã bị thay",
    8: "đáp án sai: ngưỡng trúng thưởng nay là 20 triệu (112/VBHN-VPQH Điều 15), bản nháp lấy 10 triệu của Thông tư 92/2015",
    9: "nguồn Nghị định 100/2016 sửa nghị định đã bị thay",
    12: "nguồn Luật 106/2016 sửa luật đã bị thay",
    14: "hỏi về hạ tầng của cơ quan thuế",
    15: "hỏi về quyền tra cứu của cơ quan, không phải người nộp thuế",
    22: "Luật Hỗ trợ doanh nghiệp nhỏ và vừa, ngoài phạm vi trợ lý",
    26: "Luật Doanh nghiệp, ngoài phạm vi trợ lý",
    27: "Luật Doanh nghiệp, ngoài phạm vi trợ lý",
    35: "gần giống gqa_053",
    36: "gần giống gqa_053",
    39: "dự phòng", 40: "dự phòng", 45: "dự phòng", 46: "dự phòng, có lỗi chính tả",
    49: "không thật sự thiếu dữ kiện: trên hay dưới 1 tỷ đồng đều dùng hai loại hóa đơn đó",
    51: "dự phòng: vẫn trả lời được \"có, nếu đủ điều kiện\"",
    52: "Thông tư 92/2015 sửa Thông tư 156/2013, quy định gốc đã bị thay",
    54: "thuế khoán đã bỏ từ 01/01/2026 (198/2025/QH15 Điều 10)",
    58: "đáp án chỉ dẫn sang phụ lục",
    59: "đáp án dẫn Nghị định 126/2020, đã hết hiệu lực",
    61: "hỏi về mẫu biên lai của cơ quan thuế",
    62: "ghép hai chế độ kế toán thay thế nhau (Thông tư 99/2025 và 133/2016)",
    74: "đáp án chỉ dẫn sang danh mục",
    76: "dự phòng: cuộc thi trong casino quá xa thực tế",
}
TITLES = {"single_clause": "Nhóm 1. Tra cứu một điều khoản", "multi_hop": "Nhóm 2. Hai văn bản",
          "temporal_validity": "Nhóm 3. Trước và sau khi luật đổi (từng cặp)", "ambiguous": "Nhóm 4. Thiếu dữ kiện, cần hỏi lại",
          "out_of_scope_easy": "Nhóm 5a. Ngoài phạm vi, dễ", "out_of_scope_hard": "Nhóm 5b. Ngoài phạm vi, khó"}


def number(row: dict) -> int:
    return int(row["id"].rsplit("_", 1)[1])


def assemble(drafts: list[dict]) -> list[dict]:
    """The proposed rows in order, edited, with a dev/test half; the two rows of a temporal pair stay together."""
    by_number = {number(r): r for r in drafts}
    if unread := set(by_number) - {n for group in KEEP.values() for n in group} - set(DROPPED):
        raise SystemExit(f"câu nháp chưa có quyết định: {sorted(unread)}")
    rows: list[dict] = []
    for category, numbers in KEEP.items():
        for position, n in enumerate(numbers):
            draft = by_number[n]
            if draft["category"] != category:
                raise SystemExit(f"gv2_{n:03d} là {draft['category']}, không phải {category}")
            pair = category == "temporal_validity"
            rows.append({**{k: v for k, v in draft.items() if k != "warnings"}, **EDITS.get(n, ({}, ""))[0],
                         "origin": draft["id"], "reviewer_edited": n in EDITS,
                         "pair_id": f"gv2_pair_{position // 2 + 1}" if pair else None,
                         "split": ("dev", "test")[(position // 2 if pair else position) % 2]})
    for position, row in enumerate(rows, 1):
        row["id"] = f"g2_{position:03d}"
    return rows


def check(rows: list[dict], chunks: dict[str, dict]) -> list[str]:
    """Problems that stop the build."""
    found = [] if Counter(r["category"] for r in rows) == Counter(MIX) else ["số câu từng nhóm không đúng"]
    for row in rows:
        if not row["reference_answer"].strip() or not row["query"].strip():
            found.append(f"{row['id']}: thiếu câu hỏi hoặc đáp án")
        if not row["source_chunk_ids"] and not row["must_refuse"]:
            found.append(f"{row['id']}: không có nguồn")
        for chunk_id in row["source_chunk_ids"]:
            chunk, day = chunks.get(chunk_id), date.fromisoformat(row["as_of_date"])
            if chunk is None:
                found.append(f"{row['id']}: không còn đoạn {chunk_id}")
                continue
            starts = [d for d in (chunk["chunk_from"], chunk["document_from"]) if d]
            ends = [d for d in (chunk["chunk_to"], chunk["document_to"]) if d]
            if any(d > day for d in starts) or any(d <= day for d in ends):
                found.append(f"{row['id']}: {chunk['number']} {chunk['path']} không có hiệu lực ngày {day}")
            if chunk["number"] in STALE + NOT_TAX:
                found.append(f"{row['id']}: nguồn {chunk['number']} thuộc danh sách loại")
    return found


def page(rows: list[dict], drafts: list[dict]) -> str:
    lines = ["# Bộ câu hỏi vàng mới: 50 câu đề xuất, chờ anh duyệt", "",
             "Câu hỏi do `gemini-3.6-flash` soạn từ đoạn luật chưa bộ nào dùng; trợ lý đã đọc từng câu với nguồn, sửa và chọn.",
             "Anh chỉ cần ghi số câu muốn **bỏ** hoặc **sửa**; các câu còn lại coi là giữ.", ""]
    edits = {f"gv2_{n:03d}": why for n, (_, why) in EDITS.items()}
    for category, title in TITLES.items():
        lines += [f"## {title} ({MIX[category]} câu)", ""]
        for row in (r for r in rows if r["category"] == category):
            lines += [f"### {row['id']}", f"- **Hỏi** ({row['as_of_date']}): {row['query']}",
                      f"- **Đáp án:** {row['reference_answer']}"]
            if row["expected_doc"]:
                others = f"; kèm {', '.join(dict.fromkeys(row['secondary_docs']))}" if row["secondary_docs"] else ""
                lines.append(f"- **Nguồn:** {row['expected_doc']}, {row['expected_path']}{others}")
            if row["origin"] in edits:
                lines.append(f"- **Đã sửa:** {edits[row['origin']]}")
            if row["source_excerpt"]:
                lines += ["", *(f"> {line}" for line in row["source_excerpt"].splitlines())]
            lines.append("")
    lines += ["## Câu nháp đã bỏ", "", "| Câu | Lý do | Câu hỏi |", "|---|---|---|"]
    lines += [f"| {r['id']} | {DROPPED[number(r)]} | {r['query'][:140]} |" for r in drafts if number(r) in DROPPED]
    return "\n".join(lines) + "\n"


async def load_chunks(ids: list[str]) -> dict[str, dict]:
    async with get_session_factory()() as session:
        found = await session.execute(text(
            "SELECT c.id::text AS id, d.document_number AS number, c.structure_path AS path, c.effective_from AS chunk_from, "
            "c.effective_to AS chunk_to, d.effective_from AS document_from, d.effective_to AS document_to "
            "FROM legal_chunks c JOIN legal_documents d ON d.id = c.document_id "
            "WHERE c.status = 'active' AND d.status = 'active' AND c.id::text = ANY(:ids)"), {"ids": ids})
        return {r["id"]: dict(r) for r in found.mappings()}


async def main_async(approve: bool) -> None:
    drafts = [json.loads(line) for line in DRAFTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = assemble(drafts)
    chunks = await load_chunks([i for r in rows for i in r["source_chunk_ids"]])
    if problems := check(rows, chunks):
        raise SystemExit("\n".join(problems))
    target = HERE / ("golden_v2.jsonl" if approve else "golden_candidates_v2_proposed.jsonl")
    target.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    (HERE / "GOLDEN_CANDIDATES_V2_PROPOSED.md").write_text(page(rows, drafts), encoding="utf-8")
    sources = {(chunks[i]["number"], article(chunks[i]["path"])) for r in rows for i in r["source_chunk_ids"]}
    print(json.dumps({"file": target.name, "rows": len(rows), "split": dict(Counter(r["split"] for r in rows)),
                      "edited": sum(r["reviewer_edited"] for r in rows), "articles": len(sources),
                      "documents": len({n for n, _ in sources})}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--approve", action="store_true", help="write golden_v2.jsonl (after a person approved the page)")
    asyncio.run(main_async(parser.parse_args().approve))
