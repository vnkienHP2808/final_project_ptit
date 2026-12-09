"""Per-account memory: pure rules (research 2026-11-17-user-memory-research §4.2, decided 17/11).

- Address: how the user wants to be addressed and how the assistant names itself. Read from the user's own words by
  rules (a distinctive pronoun pair, or an explicit "gọi tôi là chị"); the assistant mirrors the pair, "tao/mày"
  included (decided 17/11). Only the tone changes, never the content or its sources.
- Notes (preference, fact, correction): proposed by a cheap model after the turn, kept only with a verbatim quote of
  the user's words (the conversation_memory principle: remember what the user said, never what the model inferred).
"""

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field

DEFAULT_ADDRESS = {"user": "anh/chị", "self": "em"}
NOTE_KINDS = ("preference", "fact", "correction")
NOTES_IN_PROMPT = 5

# The pair the assistant answers with when the user names themselves this way: (what to call the user, self).
SELF_PAIRS = {
    "tao": ("mày", "tao"),
    "anh": ("anh", "em"),
    "chị": ("chị", "em"),
    "bố": ("bố", "con"),
    "mẹ": ("mẹ", "con"),
    "ông": ("ông", "cháu"),
    "bà": ("bà", "cháu"),
    "cô": ("cô", "cháu"),
    "chú": ("chú", "cháu"),
    "bác": ("bác", "cháu"),
    "tớ": ("cậu", "tớ"),
}
# How the user may call the assistant; with a self pronoun it fixes the assistant's own word.
BOT_TERMS = ("mày", "em", "con", "cháu", "cậu", "bạn")
VERBS = (r"hỏi|muốn|cần|nhờ|bảo|đang|định|vừa|có|là|thấy|nói|tính|xem|biết|không|chưa|đã|sẽ|cũng|thì|mới|phải|"
         r"lấy|gửi|kê|khai|nộp|bán|mua|làm")
_SELF = re.compile(r"(?:^|[.!?,;:\n]\s*|\b(?:thế|vậy|nhưng|còn|giờ)\s+)(" + "|".join(SELF_PAIRS) + r")\s+(?:" + VERBS
                   + r")\b", re.I)
_BOT = re.compile(r"(?:\b(?:hỏi|nhờ|bảo|cho|giúp|với|ơi)\s+(" + "|".join(BOT_TERMS) + r")\b|\b(" + "|".join(BOT_TERMS)
                  + r")\s+(?:ơi|à|nhé|nha|giúp|tính|xem|trả lời|có biết|biết|làm|cho|đâu)\b)", re.I)
_CALL_ME = re.compile(r"\bgọi\s+(?:tôi|tao|tớ|mình|em|anh|chị)\s+là\s+([^\s,.!?;:]+)", re.I)
_SELF_IS = re.compile(r"\b(?:xưng|tự xưng)\s+(?:là\s+)?([^\s,.!?;:]+)", re.I)
_RESET = re.compile(r"\b(?:xưng hô|gọi)\s+(?:như\s+)?bình thường\b", re.I)


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


def _pair_for_user_term(term: str) -> tuple[str, str]:
    """The assistant's own word for a chosen user term ("chị" -> "em", "bố" -> "con", "mày" -> "tao")."""
    for call, own in SELF_PAIRS.values():
        if call == term:
            return call, own
    return term, DEFAULT_ADDRESS["self"]


def detect_address(text: str) -> dict | None:
    """The address pair the user's message asks for, or None when it shows none. An explicit request wins over the
    pronouns the user happens to use; "xưng hô bình thường" goes back to the default."""
    text = _norm(text)
    if _RESET.search(text):
        return dict(DEFAULT_ADDRESS)
    if m := _CALL_ME.search(text):
        call, own = _pair_for_user_term(m.group(1).lower())
        if s := _SELF_IS.search(text[m.end():]):
            own = s.group(1).lower()
        return {"user": call, "self": own}
    own_word = next((m.group(1).lower() for m in _SELF.finditer(text)), None)
    bot = next((next(g for g in m.groups() if g).lower() for m in _BOT.finditer(text)), None)
    if own_word == "tao" or bot == "mày":
        return {"user": "mày", "self": "tao"}
    if own_word in SELF_PAIRS:
        call, own = SELF_PAIRS[own_word]
        if bot in ("em", "con", "cháu") and own_word not in ("tớ",):
            own = bot
        return {"user": call, "self": own}
    if bot == "cậu":
        return {"user": "cậu", "self": "tớ"}
    return None


def _cap(word: str) -> str:
    return word[:1].upper() + word[1:]


_ANH_CHI = re.compile(r"\b([Aa])nh/chị\b")
_SELF_EM = re.compile(r"(^|[.!?:]\s+|\n)Em(?=\s)|(?<=\s)em(?=\s+(?:tìm|chưa|cần|sẽ|đã|không|có|xin|hiểu|tính|trả lời|"
                      r"đọc|ghi|nhớ|thấy|chỉ|gửi|kiểm tra|tra cứu|đề xuất|liệt kê|giúp|hỏi)\b)")


def apply_address(text: str, address: dict | None) -> str:
    """Code-written and model-written text in the user's address: "anh/chị" becomes their term; the assistant's "em"
    becomes its own word when that is not "em". Nothing else changes."""
    if not text or not address or address == DEFAULT_ADDRESS:
        return text
    user, own = address.get("user") or DEFAULT_ADDRESS["user"], address.get("self") or DEFAULT_ADDRESS["self"]
    out = _ANH_CHI.sub(lambda m: _cap(user) if m.group(1) == "A" else user, text)
    if own != "em":
        out = _SELF_EM.sub(lambda m: (m.group(1) or "") + (_cap(own) if m.group(0).endswith("Em") else own),
                           out)
    return out


def address_instruction(address: dict | None) -> str:
    """How a model-written reply addresses the user, told before it writes (live 22/11: a reply streamed in
    "mình/bạn" was prefixed with the remembered "tao/mày" afterwards, so what was saved differed from what was shown).
    """
    if not address or address == DEFAULT_ADDRESS:
        return ("chưa có cách xưng hô ghi nhớ; xưng hô theo cách người dùng gọi trong câu mới (người dùng gọi bạn là "
                "em và tự xưng anh thì đáp em/anh); nếu chưa rõ thì dùng mình/bạn.")
    user, own = address.get("user") or DEFAULT_ADDRESS["user"], address.get("self") or DEFAULT_ADDRESS["self"]
    return (f"người dùng đã chọn cách xưng hô và hệ thống đã ghi nhớ: gọi người dùng là «{user}», tự xưng là «{own}». "
            f"Dùng đúng cặp này ngay từ câu đầu và trong cả lời đáp, không đổi sang cặp khác.")


def address_lead(answer: str, address: dict | None) -> str:
    """The answer with a short code-written opening in the user's address when it is not the default and the answer
    does not address them yet (live 17/11: the agent wrote impersonal statements, so a remembered "tao/mày" never
    showed). No legal content; nothing for the default address."""
    if not answer or not address or address == DEFAULT_ADDRESS:
        return answer
    user, own = address.get("user") or "", address.get("self") or ""
    if not user or re.search(rf"(?<!\w){re.escape(user)}(?!\w)", answer[:300], re.I):
        return answer
    return f"{_cap(own)} trả lời {user} nhé.\n\n{answer}"


# --- Memory v2 (research 2026-11-17-memory-v2-research, decided 17/11) -----------------------------------------------

# Explicit commands, handled in the turn itself and confirmed in the answer (ChatGPT "Memory updated"). Only an
# imperative at the start of a sentence counts: "tôi quên nộp tờ khai thì bị phạt?" is a tax question, not a command.
# A command opens a sentence or a clause ("tao hỏi mày, nhớ là …"); never follows a subject ("tôi nhớ là …")
_LEAD = r"(?:^|[.!?,;\n]\s*)(?:thôi\s*,?\s*)?(?:(?:hãy|em|mày|bạn|trợ lý|con|cháu)\s*,?\s+)?"
_REMEMBER = re.compile(_LEAD + r"(?:ghi\s+)?nhớ\s+(?:giúp|hộ|giùm|cho)?\s*(?:(?:tôi|tao|mình|anh|chị|bố|mẹ)\s+)?"
                       r"(?:là|rằng)\s+([^.!?\n]{3,200})", re.I)
_FROM_NOW = re.compile(_LEAD + r"(?:từ\s+(?:giờ|nay|bây\s+giờ)(?:\s+trở\s+đi|\s+về\s+sau)?|lần\s+sau|sau\s+này)"
                       r"\s*,?\s+([^.!?\n]{3,200})", re.I)
_FORGET_ALL = re.compile(_LEAD + r"(?:quên|xóa)\s+(?:hết|tất\s+cả|toàn\s+bộ)\s+(?:những\s+)?(?:gì|điều|ghi\s+nhớ)",
                         re.I)
_FORGET = re.compile(_LEAD + r"(?:quên|bỏ\s+qua|đừng\s+nhớ)\s+(?:giúp|hộ|đi)?\s*(?:chuyện|việc|điều|ghi\s+nhớ|là)\s+"
                     r"([^.!?\n]{2,200}?)(?:\s+(?:đi|nhé|nha|nhá))?\s*(?:[.!?\n]|$)", re.I)
_STYLE_WORDS = re.compile(r"\b(?:trả\s+lời|viết|ghi|gọi|xưng|đừng|không\s+cần|hãy|luôn|ngắn|dài|chi\s+tiết|bảng|"
                          r"liệt\s+kê|trích|nêu|giải\s+thích|tóm\s+tắt)\b", re.I)

# Never kept, even when asked (as Claude): account and ID numbers, passwords and codes.
_SENSITIVE = re.compile(r"(?<![\d.,])\d{9,19}(?![\d.,])|\b(?:mật\s+khẩu|password|mã\s+pin|\bpin\b|otp|số\s+tài\s+khoản|"
                        r"\bstk\b|cccd|cmnd|căn\s+cước|hộ\s+chiếu|số\s+thẻ)\b", re.I)


def is_sensitive(text: str) -> bool:
    return bool(_SENSITIVE.search(_norm(text or "")))


def detect_command(text: str) -> dict | None:
    """An explicit memory command in the user's message: {"action": "remember", "kind", "content"},
    {"action": "forget", "content"} or {"action": "forget_all"}; None for any other message."""
    text = _norm(text)
    if _FORGET_ALL.search(text):
        return {"action": "forget_all"}
    if m := _FORGET.search(text):
        return {"action": "forget", "content": m.group(1).strip()}
    if m := _REMEMBER.search(text):
        clause = m.group(1).strip()
        kind = "preference" if _STYLE_WORDS.search(clause) else "fact"
        return {"action": "remember", "kind": kind, "content": f"Người dùng dặn: {clause}"}
    # "từ giờ …" ending in "?" is a question about a period ("từ giờ đến cuối năm … không?"), not an instruction
    if (m := _FROM_NOW.search(text)) and text[m.end():m.end() + 1] != "?" and _STYLE_WORDS.search(m.group(1)):
        return {"action": "remember", "kind": "preference", "content": f"Người dùng dặn: từ nay {m.group(1).strip()}"}
    return None


# Topics of the memory page (as Claude's memory "topics"): each memory belongs to one.
TOPICS = ("Xưng hô", "Cách muốn được trả lời", "Vai trò và công việc", "Chủ đề hay hỏi", "Góp ý đã sửa")
KIND_TOPIC = {"address": "Xưng hô", "preference": "Cách muốn được trả lời", "fact": "Vai trò và công việc",
              "correction": "Góp ý đã sửa"}


def topic_of(row: dict) -> str:
    return row.get("topic") or KIND_TOPIC.get(row.get("kind") or "", "Vai trò và công việc")


def memory_confirmation(saved: list[dict], forgotten: list[str], refused: bool) -> str:
    """The code-written line opening the answer when the user's message changed the memory."""
    parts = []
    if saved:
        parts.append("Em đã ghi nhớ: " + "; ".join(s["content"].removeprefix("Người dùng dặn: ") for s in saved) + ".")
    if forgotten:
        parts.append("Em đã quên: " + "; ".join(forgotten) + ".")
    if refused:
        parts.append("Em không lưu thông tin nhạy cảm như số tài khoản, số giấy tờ hay mật khẩu.")
    return " ".join(parts)


# Past conversations (as Claude's conversation_search): searched only when the user refers to them.
_HISTORY = re.compile(r"\b(?:lần\s+trước|hôm\s+(?:trước|qua|kia)|tuần\s+trước|tháng\s+trước|trước\s+đây|lúc\s+nãy|"
                      r"như\s+(?:đã|tôi\s+đã|em\s+đã)\s+(?:hỏi|nói|bảo)|(?:em|mày|bạn)\s+(?:đã\s+)?(?:bảo|nói|trả\s+lời)"
                      r"\s+(?:là|rằng|hôm)|đã\s+hỏi\s+(?:rồi|trước)|câu\s+(?:hỏi\s+)?(?:trước|cũ))\b", re.I)


def refers_to_history(text: str) -> bool:
    return bool(_HISTORY.search(_norm(text or "")))


def memory_block(memory: dict | None) -> str:
    """The prompt block: how to address the user, then the notes relevant to this question. Empty without memory."""
    if not memory:
        return ""
    address = memory.get("address") or DEFAULT_ADDRESS
    lines = [f"\n\nXƯNG HÔ: gọi người dùng là «{address['user']}», tự xưng là «{address['self']}» trong toàn bộ câu "
             "trả lời (chỉ đổi cách xưng hô, không đổi nội dung, số liệu hay căn cứ)."]
    notes = memory.get("notes") or []
    if notes:
        lines.append("GHI NHỚ VỀ NGƯỜI DÙNG (do chính người dùng nói ở các cuộc trò chuyện trước; dùng khi liên quan, "
                     "không thay căn cứ pháp lý, số liệu vẫn lấy từ hệ thống):")
        lines += [f"- {n}" for n in notes[:NOTES_IN_PROMPT]]
    habits = memory.get("habits") or []
    if habits:
        lines.append("THÓI QUEN RÚT RA TỪ NHIỀU CUỘC TRÒ CHUYỆN (để trả lời đúng ý; không phải căn cứ, không nhắc lại "
                     "với người dùng nếu không liên quan):")
        lines += [f"- {h}" for h in habits[:4]]
    recent = memory.get("recent") or []
    if recent:
        lines.append("CÁC CUỘC TRÒ CHUYỆN GẦN ĐÂY CỦA NGƯỜI DÙNG (chỉ để hiểu khi họ nhắc lại; không phải căn cứ):")
        lines += [f"- {r['date']}: {r['title'][:90]}" + (f" — hỏi: {r['question'][:110]}" if r.get("question") else "")
                  for r in recent[:8]]
    history = memory.get("history") or []
    if history:
        lines.append("ĐOẠN TRÒ CHUYỆN CŨ LIÊN QUAN (người dùng vừa nhắc tới; câu trả lời cũ có thể đã lỗi thời, "
                     "mọi kết luận vẫn phải dựa trên căn cứ hiện hành):")
        for h in history:
            lines.append(f"- Ngày {h['date']}, người dùng hỏi: {h['question'][:300]}\n  Trợ lý đã trả lời: "
                         f"{(h.get('answer') or '')[:600]}")
    cases = memory.get("cases") or []
    if cases:
        lines.append("CA ĐÃ ĐƯỢC CHUYÊN GIA SỬA (câu hỏi tương tự trước đây bị trả lời sai; tránh lặp lại lỗi, "
                     "vẫn phải trích căn cứ hiện hành):")
        for case in cases:
            labels = case.get("labels") or []  # the passages the expert cited, in NGUỒN (CASE_STORE_20261127)
            lines.append(f"- Câu hỏi: {case['question'][:300]}\n  Câu trả lời đúng: {case['corrected_answer'][:900]}"
                         + (f"\n  Lý do sửa: {case['reason'][:300]}" if case.get("reason") else "")
                         + (f"\n  Căn cứ chuyên gia đã dẫn, đã có trong NGUỒN: {', '.join(f'[{x}]' for x in labels)}"
                            if labels else ""))
    return "\n".join(lines)


class MemoryProposal(BaseModel):
    action: Literal["add", "forget"]
    kind: Literal["preference", "fact", "correction"]
    content: str = Field(min_length=3, max_length=200, description="Một câu ngắn tiếng Việt, ngôi thứ ba về người dùng")
    quote: str = Field(min_length=2, max_length=300, description="Nguyên văn lời người dùng chứa điều này")


class MemoryProposals(BaseModel):
    items: list[MemoryProposal] = Field(default_factory=list, max_length=3)


class HabitProposal(BaseModel):
    topic: Literal["Vai trò và công việc", "Chủ đề hay hỏi", "Cách muốn được trả lời"]
    content: str = Field(min_length=5, max_length=160, description="Một câu ngắn về thói quen, ngôi thứ ba")
    evidence: list[str] = Field(min_length=2, max_length=12, description="Mã các câu hỏi chứng minh, ví dụ Q3")


class HabitProposals(BaseModel):
    items: list[HabitProposal] = Field(default_factory=list, max_length=5)


MIN_HABIT_SESSIONS = 2  # a habit needs at least two different conversations (decided 17/11)


def checked_habits(items: list[HabitProposal], questions: dict[str, dict]) -> list[dict]:
    """Keep only habits whose evidence is real questions of the user from at least two conversations; the count and
    the number of conversations are written by code, never by the model."""
    kept = []
    for item in items:
        evidence = [questions[q] for q in dict.fromkeys(item.evidence) if q in questions]
        sessions = {q["session_id"] for q in evidence}
        if len(evidence) < 2 or len(sessions) < MIN_HABIT_SESSIONS or is_sensitive(item.content):
            continue
        content = item.content.strip().rstrip(".")
        counted = f"{content} ({len(evidence)} lần, {len(sessions)} cuộc trò chuyện)"
        kept.append({"topic": item.topic, "content": counted,
                     "evidence": {"question_ids": [q["id"] for q in evidence], "count": len(evidence),
                                  "sessions": len(sessions)}})
    return kept


def quote_in(quote: str, *texts: str) -> bool:
    """The quote is verbatim (whitespace and case aside) in one of the user's texts."""
    q = " ".join(_norm(quote).lower().split())
    return bool(q) and any(q in " ".join(_norm(t).lower().split()) for t in texts if t)


def notes_text(rows: list[dict]) -> list[str]:
    return [r["content"] for r in rows if r.get("kind") in NOTE_KINDS]
