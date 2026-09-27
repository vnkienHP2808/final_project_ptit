"""Normalization of extracted legal text before structure parsing."""

import re
import unicodedata

PAGE_NUMBER = re.compile(r"^\s*(?:-\s*\d+\s*-|Trang\s+\d+(?:\s*/\s*\d+)?)\s*$", re.IGNORECASE)
HEADING = re.compile(r"^(?:Chương|Mục|Điều|Phần)\s+\S+", re.IGNORECASE)
SENTENCE_END = (".", ":", ";", "!", "?")
LIST_ITEM = re.compile(r"^(?:\d+\.|[a-zđ]\))\s")


def clean_legal_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    lines: list[str] = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if PAGE_NUMBER.match(line):
            continue
        previous = lines[-1] if lines else ""
        if (
            line
            and previous
            and line[0].islower()
            and not LIST_ITEM.match(line)
            and not previous.endswith(SENTENCE_END)
            and not HEADING.match(previous)
        ):
            # A line broken in the middle of a sentence (typical of PDF extraction).
            lines[-1] = f"{previous} {line}"
            continue
        lines.append(line)
    joined = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()
