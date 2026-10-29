"""Structure-aware chunking.

- One parent chunk per Article (level "dieu", full text, not embedded) for context expansion.
- Child chunks (level "khoan") are the retrieval units: Clauses of one Article are merged until the
  minimum size is reached; an oversized Clause is split by Points, and any oversized unit by sentences.
- Every child starts with the Article heading so it is self-describing for embedding and citation.
- Each appendix (Phụ lục) gets its own parent chunk; its body (tables, lists, forms) is cut by lines into
  children under the appendix heading, so appendix text never inflates the last article. Children of a blank
  form get level "bieu_mau": stored for display, but neither embedded nor retrieved (only "khoan" is).
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from uuid import uuid4

from app.modules.ingestion.domain.structure import Appendix, Article, Clause, ParsedDocument

SENTENCE_BOUNDARY = re.compile(r"(?<=[.;:!?])\s+")


@lru_cache
def _encoder():
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    return len(_encoder().encode(text))


@dataclass
class ChunkDraft:
    key: str
    parent_key: str | None
    level: str  # dieu (parent) | khoan (retrieved) | bieu_mau (blank form, stored only)
    structure_path: str
    content: str
    token_count: int
    order_no: int = 0


@dataclass
class _Unit:
    label: str  # clause number or point letter
    text: str


def _range_label(labels: list[str]) -> str:
    if len(labels) == 1:
        return labels[0]
    if all(label.isdigit() for label in labels):
        numbers = [int(label) for label in labels]
        if numbers == list(range(numbers[0], numbers[-1] + 1)):
            return f"{labels[0]}–{labels[-1]}"
    else:
        codes = [ord(label) for label in labels]
        if codes == list(range(codes[0], codes[-1] + 1)):
            return f"{labels[0]}–{labels[-1]}"
    return ", ".join(labels)


def _group(units: list[_Unit], prefix: str, min_tokens: int, max_tokens: int) -> list[list[_Unit]]:
    """Greedy grouping of units that each fit within max_tokens together with the prefix."""

    def size(group: list[_Unit]) -> int:
        return count_tokens("\n".join([prefix, *(u.text for u in group)]))

    groups: list[list[_Unit]] = []
    buffer: list[_Unit] = []
    for unit in units:
        if buffer and size([*buffer, unit]) > max_tokens:
            groups.append(buffer)
            buffer = []
        buffer.append(unit)
        if size(buffer) >= min_tokens:
            groups.append(buffer)
            buffer = []
    if buffer:
        if groups and size([*groups[-1], *buffer]) <= max_tokens:
            groups[-1].extend(buffer)
        else:
            groups.append(buffer)
    return groups


def _hard_wrap(sentence: str, prefix: str, max_tokens: int) -> list[str]:
    words, pieces, current = sentence.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and count_tokens(f"{prefix}\n{candidate}") > max_tokens:
            pieces.append(current)
            current = word
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def _split_sentences(text: str, prefix: str, max_tokens: int) -> list[str]:
    sentences: list[str] = []
    for sentence in SENTENCE_BOUNDARY.split(text):
        if not sentence.strip():
            continue
        if count_tokens(f"{prefix}\n{sentence}") > max_tokens:
            sentences.extend(_hard_wrap(sentence, prefix, max_tokens))
        else:
            sentences.append(sentence)
    groups = _group([_Unit(str(i), s) for i, s in enumerate(sentences)], prefix, 0, max_tokens)
    # min_tokens=0 flushes after every unit; re-pack greedily up to max_tokens instead.
    packed: list[str] = []
    for group in groups:
        text_part = " ".join(u.text for u in group)
        if packed and count_tokens(f"{prefix}\n{packed[-1]} {text_part}") <= max_tokens:
            packed[-1] = f"{packed[-1]} {text_part}"
        else:
            packed.append(text_part)
    return packed


class _Builder:
    def __init__(self, min_tokens: int, max_tokens: int) -> None:
        if min_tokens >= max_tokens:
            raise ValueError("min_tokens must be smaller than max_tokens")
        self.min_tokens = min_tokens
        self.max_tokens = max_tokens
        self.chunks: list[ChunkDraft] = []

    def emit(self, parent_key: str | None, path: str, content: str, level: str = "khoan") -> str:
        key = str(uuid4())
        self.chunks.append(
            ChunkDraft(
                key=key,
                parent_key=parent_key,
                level=level,
                structure_path=path,
                content=content,
                token_count=count_tokens(content),
                order_no=len(self.chunks),
            )
        )
        return key

    def emit_text(self, parent_key: str | None, path: str, prefix: str, text: str) -> None:
        """Emit `prefix + text`, splitting by sentences into numbered parts when it is too long."""
        content = f"{prefix}\n{text}" if prefix else text
        if count_tokens(content) <= self.max_tokens:
            self.emit(parent_key, path, content)
            return
        parts = _split_sentences(text, prefix, self.max_tokens)
        for index, part in enumerate(parts, start=1):
            self.emit(parent_key, f"{path} (phần {index}/{len(parts)})", f"{prefix}\n{part}" if prefix else part)

    def article(self, article: Article) -> None:
        heading = article.heading()
        base_path = f"Điều {article.number}"
        parent_key = self.emit(None, base_path, article.full_text(), level="dieu")

        if not article.clauses:
            self.emit_text(parent_key, base_path, heading, article.body or article.title)
            return

        prefix = heading
        if article.body:
            if count_tokens(f"{heading}\n{article.body}") > self.max_tokens // 2:
                # A long introduction would be copied into every clause chunk: store it once instead.
                self.emit_text(parent_key, base_path, heading, article.body)
            else:
                prefix = f"{heading}\n{article.body}"
        pending: list[_Unit] = []

        def flush_pending() -> None:
            for group in _group(pending, prefix, self.min_tokens, self.max_tokens):
                label = _range_label([u.label for u in group])
                content = "\n".join([prefix, *(u.text for u in group)])
                self.emit(parent_key, f"{base_path} > Khoản {label}", content)
            pending.clear()

        for clause in article.clauses:
            text = clause.full_text()
            if count_tokens(f"{prefix}\n{text}") <= self.max_tokens:
                pending.append(_Unit(clause.number, text))
                continue
            flush_pending()
            self.oversized_clause(parent_key, base_path, prefix, clause)
        flush_pending()

    def oversized_clause(self, parent_key: str, base_path: str, prefix: str, clause: Clause) -> None:
        clause_path = f"{base_path} > Khoản {clause.number}"
        if not clause.points:
            self.emit_text(parent_key, clause_path, prefix, clause.lead())
            return
        point_prefix = f"{prefix}\n{clause.lead()}"
        if count_tokens(point_prefix) > self.max_tokens // 2:
            # A long clause lead-in would be copied into every point chunk: emit it once, then points under the
            # article heading.
            self.emit_text(parent_key, clause_path, prefix, clause.lead())
            point_prefix = prefix
        fitting: list[_Unit] = []

        def flush_points() -> None:
            for group in _group(fitting, point_prefix, self.min_tokens, self.max_tokens):
                label = _range_label([u.label for u in group])
                content = "\n".join([point_prefix, *(u.text for u in group)])
                self.emit(parent_key, f"{clause_path} > Điểm {label}", content)
            fitting.clear()

        for point in clause.points:
            text = point.render()
            if count_tokens(f"{point_prefix}\n{text}") <= self.max_tokens:
                fitting.append(_Unit(point.letter, text))
                continue
            flush_points()
            self.emit_text(parent_key, f"{clause_path} > Điểm {point.letter}", point_prefix, text)
        flush_points()

    def appendix(self, appendix: Appendix) -> None:
        level = "bieu_mau" if appendix.is_form else "khoan"
        parent_key = self.emit(None, appendix.label, appendix.full_text(), level="dieu")
        prefix = appendix.heading()
        lines = [line for line in (appendix.attached_to, *appendix.body.splitlines()) if line.strip()]
        if not lines:
            self.emit(parent_key, appendix.label, prefix, level=level)
            return
        units: list[_Unit] = []
        for line in lines:
            if count_tokens(f"{prefix}\n{line}") <= self.max_tokens:
                units.append(_Unit("", line))
            else:
                units.extend(_Unit("", part) for part in _split_sentences(line, prefix, self.max_tokens))
        groups = _group(units, prefix, self.min_tokens, self.max_tokens)
        for index, group in enumerate(groups, start=1):
            path = appendix.label if len(groups) == 1 else f"{appendix.label} (phần {index}/{len(groups)})"
            self.emit(parent_key, path, "\n".join([prefix, *(u.text for u in group)]), level=level)


def chunk_articles(doc: ParsedDocument, min_tokens: int = 500, max_tokens: int = 1000) -> list[ChunkDraft]:
    builder = _Builder(min_tokens, max_tokens)
    if not doc.articles:
        if doc.preamble.strip():
            builder.emit_text(None, "Toàn văn", "", doc.preamble)
        return builder.chunks
    for article in doc.articles:
        builder.article(article)
    for appendix in doc.appendices:
        builder.appendix(appendix)
    return builder.chunks
