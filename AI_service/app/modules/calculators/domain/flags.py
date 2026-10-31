"""Deterministic yes/no reading of a flag fact's quote (calculator addendum, Task 1). Unclear means None.

True when a clause names the subject with no negator and the quote does not hedge. False only when every clause has
exactly the shape  [neutral]* negator ["từng"] [connector]* subject [neutral | "nào"]*  ("công ty không có quan hệ
liên kết", "chưa từng được ưu đãi"); for related_party one of those denied subjects must be "liên kết" / "quan hệ
liên kết" (a parent or subsidiary is a liên kết relation, so denying only "công ty con" does not rule it out).
Otherwise None.
"""

import re
import unicodedata

from app.shared.calculation import CitFact

# Subject phrases, matched on whole words, longest first.
KEYWORDS = {
    "related_party": ("quan hệ liên kết", "liên kết", "công ty con", "công ty mẹ"),
    "incentive": ("ưu đãi thuế", "ưu đãi", "miễn thuế", "miễn", "giảm thuế"),
    "new_business": ("mới thành lập", "dưới 12 tháng", "chưa đủ 12 tháng"),
}
RELATED_REQUIRED = frozenset({"liên kết", "quan hệ liên kết"})  # related_party False needs one of these denied
# Add words only with a test (tests/unit/test_cit_quotes.py).
NEGATORS = frozenset({"không", "chưa"})
CONNECTOR_WORDS = frozenset({"phải", "là", "có", "được"})  # only between negator and subject
CONNECTOR_PHRASES = ("bất kỳ", "thuộc diện", "được hưởng")  # whole phrases: "bất" or "kỳ" alone are not connectors
RIGHT_AFTER_NEGATOR = "từng"  # "chưa từng", "không từng"
TRAILING = "nào"              # "không có bất kỳ quan hệ liên kết nào"
NEUTRAL = ("công ty", "doanh nghiệp", "của")
HEDGES = ("không rõ", "không biết", "chưa rõ", "?")
_CLAUSE = re.compile(r"[,;.!?\n\r]| và ")
_TOKEN = re.compile(r"[^\W_]+|\S")

Item = tuple[str, str]  # ("keyword" | "connector" | "neutral" | "word", text)


def _split(phrases) -> list[tuple[str, ...]]:
    return sorted((tuple(p.split()) for p in phrases), key=len, reverse=True)


_NEUTRAL = _split(NEUTRAL)
_CONNECTORS = _split(CONNECTOR_PHRASES)


def _normal(text: str | None) -> str:
    return unicodedata.normalize("NFC", text or "").lower()


def mentions_flag(fact: CitFact) -> bool:
    quote = _normal(fact["quote"])
    return any(word in quote for word in KEYWORDS.get(fact["field"], ()))


def _parse(tokens: list[str], keywords: list[tuple[str, ...]]) -> list[Item]:
    """Subject phrases first, then neutral phrases (longest match first), each as one item; other tokens are words."""
    items: list[Item] = []
    i = 0
    while i < len(tokens):
        for kind, phrases in (("keyword", keywords), ("connector", _CONNECTORS), ("neutral", _NEUTRAL)):
            phrase = next((p for p in phrases if tuple(tokens[i:i + len(p)]) == p), None)
            if phrase:
                items.append((kind, " ".join(phrase)))
                i += len(phrase)
                break
        else:
            items.append(("word", tokens[i]))
            i += 1
    return items


def _has_keyword(clause: list[Item]) -> bool:
    return any(kind == "keyword" for kind, _ in clause)


def _has_negator(clause: list[Item]) -> bool:
    return any(kind == "word" and text in NEGATORS for kind, text in clause)


def _denied_subject(clause: list[Item]) -> str | None:
    """The subject of a clause shaped [neutral]* negator ["từng"] [connector]* subject [neutral | "nào"]*, else None."""
    i = 0
    while i < len(clause) and clause[i][0] == "neutral":
        i += 1
    if i >= len(clause) or clause[i][0] != "word" or clause[i][1] not in NEGATORS:
        return None
    i += 1
    if i < len(clause) and clause[i] == ("word", RIGHT_AFTER_NEGATOR):
        i += 1
    while i < len(clause) and (clause[i][0] == "connector"
                               or (clause[i][0] == "word" and clause[i][1] in CONNECTOR_WORDS)):
        i += 1
    if i >= len(clause) or clause[i][0] != "keyword":
        return None
    subject = clause[i][1]
    if NEGATORS & set(subject.split()):
        return None  # "không chưa đủ 12 tháng": a negated negative is not a plain denial
    rest = clause[i + 1:]
    if (all(kind == "neutral" or (kind, text) == ("word", TRAILING) for kind, text in rest)
            and sum(1 for item in rest if item == ("word", TRAILING)) <= 1):  # one "nào", not "nào nào"
        return subject
    return None


def read_flag(fact: CitFact) -> bool | None:
    explicit = fact.get("value")
    if isinstance(explicit, bool):
        return explicit
    field = fact["field"]
    keywords = _split(KEYWORDS.get(field, ()))
    quote = _normal(fact["quote"])
    if not keywords or any(hedge in quote for hedge in HEDGES):
        return None  # a question or an "I don't know" is not an answer
    clauses = [c for c in (_parse(_TOKEN.findall(part), keywords) for part in _CLAUSE.split(quote)) if c]
    if any(_has_keyword(c) and not _has_negator(c) for c in clauses):
        return True
    subjects = [_denied_subject(c) for c in clauses]
    if not subjects or None in subjects:
        return None  # a clause that is not a plain denial: unknown word, stray connector, double negation, ...
    if field == "related_party" and not RELATED_REQUIRED & set(subjects):
        return None  # "không có công ty con" alone does not rule out another liên kết relation: ask
    return False
