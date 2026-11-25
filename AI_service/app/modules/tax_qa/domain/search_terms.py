"""Bounded lexical alternatives for user phrasing; these retrieve text, never decide a legal rule."""

import re


def legal_action_terms(query: str) -> list[str]:
    """Explicit action/timing phrases, separated from background entity and bookkeeping terms."""
    text = " ".join(query.lower().split())
    anchors = []
    if "ấn định thuế" in text:
        anchors.append("ấn định thuế")
    if re.search(r"h(?:[oó]a|oá) đơn", text):
        if re.search(r"thời điểm|ngay khi|khi nhận|lúc nào|bao giờ", text):
            anchors.append("thời điểm lập hóa đơn")
    return anchors


def legal_search_terms(query: str, keywords: list[str]) -> list[str]:
    text = " ".join(query.lower().split())
    anchors = legal_action_terms(query)
    # The statutory wording reverses this phrase ("địa bàn tỉnh cùng với...").
    # Retain both lexical forms, without deciding whether the rule applies.
    if "cùng tỉnh" in text or "tỉnh cùng" in text:
        anchors.extend(["tỉnh cùng", "cùng tỉnh"])
    elif "khác tỉnh" in text or "tỉnh khác" in text:
        anchors.extend(["tỉnh khác", "khác tỉnh"])
    if "ấn định thuế" in text and "tỷ lệ" in text and "doanh thu" in text:
        anchors.append("tỷ lệ trên doanh thu")
    if re.search(r"h(?:[oó]a|oá) đơn", text):
        if "tạm ứng" in text or "thu tiền trước" in text:
            anchors.append("thu tiền trước")
    return list(dict.fromkeys([*anchors, *(k.strip() for k in keywords if k.strip())]))[:5]
