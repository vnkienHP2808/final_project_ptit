"""Checks that a model's citations are real: the quote must be text of the cited passage (spec 4.3.3, validate).

A label that exists proves nothing on its own: the model can attach a valid [C1] to a sentence the passage never
contains. `check_quotes` therefore compares each quote with the passage the label points to, after the same
normalisation the offline evaluation uses.
"""

import re
from dataclasses import dataclass, field
from typing import Any

MIN_QUOTE_CHARS = 12  # a shorter quote ("0%", "thuế") matches almost any passage and proves nothing
ELLIPSIS = re.compile(r"\.{3}|…")
TEXT_LABEL = re.compile(r"\[(C\d+)\]")
SOURCE_SELECTION_LABEL = re.compile(r"(\[C\d+\])(?:\s*\[Q\d+\])+")
SENTENCE_BREAK = re.compile(r"(?<=[.!?;])\s+|\n+")
QUOTE_MARKS = re.compile(r"[“”\"'`*_]")
ABSENCE_ASSERTION = re.compile(r"không có quy định|không quy định", re.IGNORECASE)


def normalize(text: str) -> str:
    return " ".join(QUOTE_MARKS.sub("", text).lower().split())


def text_labels(text: str) -> set[str]:
    """Labels [C#] the answer text leans on."""
    return set(TEXT_LABEL.findall(text))


def split_claims(text: str) -> list[str]:
    claims: list[str] = []
    # Markdown enumeration is layout, not a separate factual assertion.
    text = re.sub(r"(?m)^\s*\d+\.\s+(?=\S)", "", text)
    for part in SENTENCE_BREAK.split(text):
        part = part.strip()
        if not part:
            continue
        # A citation after a sentence-ending period still supports that sentence;
        # asking a verifier to assess the bare labels creates a spurious claim.
        if claims and TEXT_LABEL.search(part) and not TEXT_LABEL.sub("", part).strip(" .,;:!?*_`-"):
            claims[-1] += " " + part
        else:
            claims.append(part)
    return claims


def unsupported_absence_claims(answer: dict[str, Any]) -> list[int]:
    """Silence in retrieved text cannot prove that the law has no requirement.

    This only guards explicit absence assertions. It does not reject supported
    exemptions or ordinary negative rules such as 'không phải nộp thuế'.
    """
    failed = []
    for i, claim in enumerate(split_claims(str(answer.get("answer", ""))), 1):
        if not ABSENCE_ASSERTION.search(claim):
            continue
        if re.search(r"nguồn|đoạn (?:văn|được|trích)", claim, re.IGNORECASE):
            continue  # An explicitly limited statement about the available evidence.
        labels = text_labels(claim)
        if not any(
            c.get("label") in labels and ABSENCE_ASSERTION.search(c.get("quote", ""))
            for c in answer.get("citations", [])
        ):
            failed.append(i)
    return failed


def source_quote_choices(content: str) -> list[str]:
    """Stable 1-based choices copied from the original passage, never rewritten."""
    # Retain short headings/exceptions too: numbering must not remove legal
    # context. The existing quote check still rejects a too-short selection.
    return [part.strip() for part in SENTENCE_BREAK.split(content) if part.strip()]


def resolve_quote_selections(answer: dict[str, Any], contexts: list[dict]) -> dict[str, Any]:
    by_label = {c["label"]: c["content"] for c in contexts}
    choices_by_label = {c["label"]: c.get("quote_choices") for c in contexts if c.get("quote_choices") is not None}
    citations = []
    for raw in answer.get("citations", []):
        citation = dict(raw)
        index = citation.pop("quote_index", None)
        if index is not None:
            choices = choices_by_label.get(citation.get("label"))
            if choices is None:
                choices = source_quote_choices(by_label.get(citation.get("label"), ""))
            # Invalid selections fail the existing quote check; never fall back
            # to model-authored text when it also supplied a bad source index.
            citation["quote"] = choices[index - 1] if type(index) is int and 1 <= index <= len(choices) else ""
        citations.append(citation)
    resolved = {**answer, "citations": citations}
    # Q indexes are source-selection UI, not claims or public citation labels.
    # Keep C labels (including invalid ones) so ordinary grounding still checks
    # them. Never move a citation to a different substantive sentence.
    if "answer" in answer:
        resolved["answer"] = SOURCE_SELECTION_LABEL.sub(r"\1", answer["answer"])
    if "caveats" in answer:
        resolved["caveats"] = [SOURCE_SELECTION_LABEL.sub(r"\1", text) for text in answer["caveats"]]
    return resolved


def contiguous_quote(quote: str) -> str:
    """Normalised quote with a leading/trailing "..." (abbreviation) removed; "" if it joins separate excerpts."""
    core = normalize(quote).strip(" .…")
    return "" if ELLIPSIS.search(core) else core


def source_quote_blocks(content: str) -> list[str]:
    """v17 choices include a heading with its following sentence when contiguous.

    Legacy Q indices remain unchanged. Joining never rewrites the source and
    must pass the same exact normalized-substring check as a normal citation.
    """
    choices = source_quote_choices(content)
    blocks, pending = [], []
    for choice in choices:
        pending.append(choice)
        if choice.rstrip().endswith((".", ";", "!", "?")):
            joined = " ".join(pending)
            blocks.extend([joined] if joinable_in_source(joined, content) else pending)
            pending = []
    if pending:
        joined = " ".join(pending)
        blocks.extend([joined] if joinable_in_source(joined, content) else pending)
    return blocks


def joinable_in_source(quote: str, source: str) -> bool:
    """The check the quote-block builders join with. Kept strict about an inner "..." so [Q#] numbering stays frozen."""
    core = contiguous_quote(quote)
    return len(core) >= MIN_QUOTE_CHARS and core in normalize(source)


def quote_in_source(quote: str, source: str) -> bool:
    text = normalize(source)
    # An inner "..." that the source itself contains ("lớn hơn số liệu của ngân hàng,...)") is source text, not a
    # join: live 30/10 such a sentence was offered as a [Q#] choice, chosen, then rejected as not verbatim.
    core = contiguous_quote(quote) or normalize(quote).strip(" .…")
    return len(core) >= MIN_QUOTE_CHARS and core in text


def source_quote_blocks_v2(content: str) -> list[str]:
    """Keep tiny numbering/heading blocks with their contiguous substantive text.

    v17/v18 quote indices stay frozen. Every joined block must still be an exact
    source substring; the quote minimum and semantic checks are not relaxed.
    """
    blocks, pending = [], ""
    for block in source_quote_blocks(content):
        combined = f"{pending} {block}".strip() if pending else block
        if pending and not joinable_in_source(combined, content):
            blocks.append(pending)
            combined = block
        if len(normalize(combined).strip(" .…")) < MIN_QUOTE_CHARS:
            pending = combined
        else:
            blocks.append(combined)
            pending = ""
    if pending:
        combined = f"{blocks[-1]} {pending}" if blocks else pending
        if blocks and joinable_in_source(combined, content):
            blocks[-1] = combined
        else:
            blocks.append(pending)
    return blocks


HINT_SENTENCES = 3
HINT_CHARS = 240


def nearest_sentences(quote: str, source: str, limit: int = HINT_SENTENCES) -> list[str]:
    """Sentences of the passage sharing most words with a failed quote: verbatim material the retry can copy."""
    wanted = set(normalize(quote).split())
    scored = []
    for sentence in split_claims(source):
        if len(normalize(sentence)) < MIN_QUOTE_CHARS:
            continue
        scored.append((len(wanted & set(normalize(sentence).split())), sentence))
    best = sorted(scored, key=lambda item: -item[0])[:limit]
    return [sentence[:HINT_CHARS] for overlap, sentence in best if overlap or not wanted]


@dataclass
class QuoteCheck:
    checked: int = 0
    unknown_labels: list[str] = field(default_factory=list)
    bad_quotes: list[str] = field(default_factory=list)  # labels whose quote is not text of that passage
    hints: dict[str, list[str]] = field(default_factory=dict)  # label -> verbatim sentences the quote could be

    @property
    def ok(self) -> bool:
        return not self.unknown_labels and not self.bad_quotes

    @property
    def failed_labels(self) -> list[str]:
        return sorted({*self.unknown_labels, *self.bad_quotes})

    def describe(self) -> str:
        parts = []
        if self.unknown_labels:
            parts.append(f"các nhãn không tồn tại trong ngữ cảnh: {', '.join(sorted(self.unknown_labels))}")
        if self.bad_quotes:
            parts.append(
                "quote không phải câu nguyên văn của đoạn được dẫn (cần sao chép từng chữ): "
                + ", ".join(sorted(self.bad_quotes))
            )
            for label in sorted(self.bad_quotes):
                if self.hints.get(label):
                    parts.append(f"có thể chép nguyên văn một câu của [{label}] như: " + " | ".join(self.hints[label]))
        return "; ".join(parts)


def check_quotes(citations: list[dict[str, Any]], context_chunks: list[dict[str, Any]]) -> QuoteCheck:
    by_label = {c["label"]: c["content"] for c in context_chunks}
    result = QuoteCheck(checked=len(citations))
    for citation in citations:
        label = citation.get("label")
        if label not in by_label:
            result.unknown_labels.append(str(label))
        elif not quote_in_source(citation.get("quote") or "", by_label[label]):
            result.bad_quotes.append(label)
            result.hints[label] = nearest_sentences(citation.get("quote") or "", by_label[label])
    return result
