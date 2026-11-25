"""Canonical names for explicitly cited consolidated-document identifiers.

Only a type immediately preceding an exact, bound VBHN identifier is changed.
Source quotations, original-law references and substantive wording stay intact.
"""

import re

WRONG_TYPE = r"(?:Nghị\s+định|Thông\s+tư|Luật|Quyết\s+định|Công\s+văn)"
VBHN = re.compile(r"\d+/(?:\d{4}/)?VBHN-[\wĐđ-]+", re.I)


def designation_pattern(number: str) -> re.Pattern:
    return re.compile(r"\b" + WRONG_TYPE + r"\s+(?:số\s+)?" + re.escape(number) + r"(?![\w/-])", re.I)


def mistaken_designations(text: str, number: str) -> list[re.Match]:
    return [match for match in designation_pattern(number).finditer(text)
            if not re.search(r"(?:không phải(?: là)?|không gọi là)\s*$", text[:match.start()], re.I)]


def canonical_document_designations(text: str, document_numbers: list[str]) -> str:
    for number in dict.fromkeys(document_numbers):
        if VBHN.fullmatch(number):
            for match in reversed(mistaken_designations(text, number)):
                text = text[:match.start()] + "Văn bản hợp nhất " + number + text[match.end():]
    return text
