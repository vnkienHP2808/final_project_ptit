"""Everyday words for what a shop pays or hands out, and the words the law uses for the same thing (09/12/2026).

A search written in the asker's words ("phí thanh toán thẻ") left the passage that rules on it out of the 30 candidates;
the law's words ("phí dịch vụ ngân hàng") put it 4th (MULTI_TAX_20261209 probe_items). Each entry names what the law
calls the thing or the party, never what the law decides about it."""

import re

LEGAL_TERMS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"phí\s+(thanh toán|quẹt|cà)\s+thẻ|phí\s+(máy\s+)?pos\b|phí\s+thẻ\b", re.I),
     "dịch vụ ngân hàng, dịch vụ trung gian thanh toán"),
    (re.compile(r"(sàn|nền tảng)[^.;,\n]{0,40}nước ngoài|nước ngoài[^.;,\n]{0,40}(sàn|nền tảng)", re.I),
     "nhà cung cấp ở nước ngoài không có cơ sở thường trú tại Việt Nam có hoạt động kinh doanh thương mại điện tử, "
     "kinh doanh dựa trên nền tảng số"),
    (re.compile(r"phí\s+(sàn|nền tảng)|hoa hồng\s+(cho\s+)?(sàn|nền tảng)", re.I),
     "chủ quản nền tảng thương mại điện tử"),
    (re.compile(r"phí\s+(giao hàng|ship|vận chuyển)|tiền\s+ship", re.I),
     "dịch vụ vận chuyển, chuyển phát hàng hóa"),
    (re.compile(r"(phụ cấp|tiền|hỗ trợ)\s+điện thoại", re.I), "khoán chi điện thoại"),
    (re.compile(r"đồng phục", re.I), "trang phục"),
    (re.compile(r"tiền\s+ăn\s+(trưa|ca)|ăn\s+giữa\s+ca|bữa\s+ăn\s+ca", re.I), "tiền ăn giữa ca, ăn trưa"),
    (re.compile(r"hết hạn|hư hỏng|tiêu hủy|hàng\s+hủy", re.I),
     "hàng hóa tiêu hủy; hàng tồn kho hết hạn sử dụng, kém, mất phẩm chất"),
    (re.compile(r"mất trộm|trộm cắp|bị\s+mất", re.I), "hàng hóa bị tổn thất, mất mát"),
    (re.compile(r"chênh lệch kiểm kê|thiếu\s+khi\s+kiểm kê|hao hụt", re.I), "hàng hóa hao hụt, thiếu hụt"),
    (re.compile(r"voucher|phiếu\s+quà|thẻ\s+quà tặng|gift\s*card", re.I), "phiếu mua hàng"),
    (re.compile(r"quà tặng|tặng\s+kèm|khuyến mãi|mua\s+\d+\s+tặng", re.I), "hàng hóa khuyến mại, cho, biếu, tặng"),
    (re.compile(r"làm\s+nhiều\s+nơi|nhiều\s+nơi\s+trả\s+lương", re.I), "thu nhập từ nhiều nơi trả thu nhập"),
    (re.compile(r"(sàn|nền tảng)\s+(tự\s+)?(trừ|khấu trừ)[^.;,\n]{0,20}thuế"
                r"|bị\s+(sàn|nền tảng)\s+(trừ|khấu trừ)", re.I),
     "khấu trừ, nộp thay thuế"),
    # the heading of group 68104 in the list of 174/2025/NĐ-CP; a shelf or a machine for rent is not premises,
    # and premises the company itself rents (an expense) are another question
    (re.compile(r"\bcho\s+((?!tiền\b)[^\s.;,]+\s+){0,6}?thuê\s+(lại\s+)?(một\s+)?(góc\s+|ô\s+)?"
                r"(quầy|gian\s+hàng|mặt\s+bằng|ki\s*-?\s*[oố]t|cửa\s+hàng|văn\s+phòng|nhà\s+kho|kho\s+bãi)"
                r"|(quầy|gian\s+hàng|mặt\s+bằng)\s+cho\s+thuê", re.I),
     "dịch vụ kinh doanh bất động sản, cho thuê nhà không để ở"),
]


def legal_wording(text: str) -> list[str]:
    """The law's words for the everyday ones in the text, each once, in the order of the table."""
    return [words for pattern, words in LEGAL_TERMS if pattern.search(text)]


def law_searches(question: str, items: list[str], area: str) -> list[str | None]:
    """For each item, a search in the law's words alone (the area's word first, nothing of the question: added to a
    search or fused with it, the law's words left the passage out of the 30 candidates; alone they put it 1st to 2nd).
    When no item has words of its own (042: "phí hoa hồng" of a foreign platform), the question's words go to the first
    items, one each; otherwise an item's search is never given words about another thing. None: no words."""
    own = [legal_wording(item) for item in items]
    left = [] if any(own) else legal_wording(question)
    out: list[str | None] = []
    for mine in own:
        words = mine or left[:1]
        if not mine and left:
            left.pop(0)
        out.append(f"{area} {'; '.join(words)}" if words else None)
    return out
