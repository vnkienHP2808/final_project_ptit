"""Reading view of one version of a legal document (spec 2026-11-19-legal-reader §3.2). Pure functions, no I/O.

An article chunk (level "dieu", path "Điều N") already holds the whole article, so the page is those chunks in order,
with the Chương/Mục headings of the version's outline put back in front of the article each one opens. A document
without articles (an official letter) is its "Toàn văn" chunks in order. Appendices are listed without their text:
the largest is close to a megabyte, so the page loads one when it is opened.

Offsets are Python string indices; for Vietnamese text (all in the Basic Multilingual Plane) they equal JavaScript's.
"""

import re

ARTICLE_PATH = re.compile(r"^Điều \d+[a-zđ]?$")
# Document numbers as Vietnamese legal texts write them: 126/2020/NĐ-CP, 67/2025/QH15, 113/VBHN-VPQH, 5744/CT-CS.
DOCUMENT_NUMBER = re.compile(r"(?<![\w/])\d{1,5}/(?:\d{4}/)?[A-ZĐ][A-ZĐ0-9]*(?:-[A-ZĐ0-9]+)*(?![\w/-])")


def is_article(chunk: dict) -> bool:
    return chunk["level"] == "dieu" and bool(ARTICLE_PATH.match(chunk["structure_path"]))


def is_appendix(chunk: dict) -> bool:
    return chunk["level"] == "dieu" and not is_article(chunk)


def _covers(article_path: str, affected: list[str]) -> bool:
    return any(path == article_path or path.startswith(article_path + " >") or path.startswith(article_path + " (")
               for path in affected)


def amended_by(article_path: str, incoming: list[dict]) -> list[dict]:
    """Incoming relations that name this article (or a part of it) in their affected paths. A relation without
    paths names no article: it is shown only with the document's relations."""
    return [{"document_id": r["document_id"], "document_number": r["document_number"],
             "relation_type": r["relation_type"], "effective_from": r["effective_from"]}
            for r in incoming if r["affected_paths"] and _covers(article_path, r["affected_paths"])]


def headings_fit(outline: dict, articles: list[dict]) -> bool:
    """The outline was parsed from the same text as these chunks: same article count, each heading's article."""
    headings = outline.get("headings")
    if not outline or headings is None or outline.get("articles") != len(articles):
        return False
    return all(0 <= h["index"] < len(articles) and articles[h["index"]]["structure_path"] == h["before"]
               for h in headings)


def reading_blocks(chunks: list[dict], outline: dict, incoming: list[dict]) -> tuple[list[dict], bool]:
    """(blocks, outline_used). `chunks`: the version's chunks with chunk_id, level, structure_path, order_no,
    content."""
    ordered = sorted(chunks, key=lambda c: (c["order_no"], c["chunk_id"]))
    articles = [c for c in ordered if is_article(c)]
    if not articles:
        return [{"kind": "text", "chunk_id": c["chunk_id"], "path": c["structure_path"], "content": c["content"]}
                for c in ordered if c["level"] != "dieu" and c["level"] != "bieu_mau"], False
    fits = headings_fit(outline, articles)
    before: dict[int, list[dict]] = {}
    for heading in outline.get("headings", []) if fits else []:
        before.setdefault(heading["index"], []).append(
            {"kind": heading["kind"], "label": heading["label"], "title": heading["title"]})
    blocks: list[dict] = []
    for index, chunk in enumerate(articles):
        blocks += before.get(index, [])
        blocks.append({"kind": "article", "chunk_id": chunk["chunk_id"], "path": chunk["structure_path"],
                       "content": chunk["content"], "amended_by": amended_by(chunk["structure_path"], incoming)})
    return blocks, fits


def appendix_items(chunks: list[dict], forms: set[str]) -> list[dict]:
    """Appendices in order, without their text. `forms`: appendix chunk ids whose children are blank forms."""
    ordered = sorted((c for c in chunks if is_appendix(c)), key=lambda c: (c["order_no"], c["chunk_id"]))
    items = []
    for chunk in ordered:
        first = chunk["content"].split("\n", 1)[0]
        label, _, title = first.partition(". ")
        items.append({"chunk_id": chunk["chunk_id"], "label": chunk["structure_path"],
                      "title": title.strip() if label.strip() == chunk["structure_path"] else "",
                      "is_form": chunk["chunk_id"] in forms, "length": len(chunk["content"])})
    return items


def focus_span(child: str, block: str) -> tuple[int, int] | None:
    """Where a cited clause chunk sits in its article's text. A clause chunk repeats the article heading (and a
    short introduction) before its clauses, and the clauses of one chunk are consecutive in the article: drop the
    repeated lines from the top until the rest is found. None when it is not found (the page marks the article)."""
    if child == block:
        return 0, len(block)
    lines = child.split("\n")
    for skip in range(1, len(lines)):
        body = "\n".join(lines[skip:]).strip()
        if not body:
            break
        start = block.find(body)
        if start >= 0:
            return start, start + len(body)
    return None


def document_numbers(texts: list[str]) -> set[str]:
    found: set[str] = set()
    for text in texts:
        found.update(DOCUMENT_NUMBER.findall(text))
    return found


def trim_preamble(lines: list[str], title: str) -> list[str]:
    """Leading preamble lines that only repeat the title in mixed case ("Hướng dẫn Chế độ kế toán doanh
    nghiệp"): the page already shows the title."""
    key = " ".join(title.casefold().split())
    start = 0
    while start < len(lines) and " ".join(lines[start].casefold().split()) in key:
        start += 1
    return lines[start:]
