"""Conservative article scoping; uncertain amendment scope is always retained."""

import re

from app.modules.tax_qa.domain.retrieval import RetrievedChunk

ARTICLE = re.compile(r"điều\s+(\d+[a-zđ]?)\b", re.IGNORECASE)
COMMAND = re.compile(r"(?m)^\s*\d+\.\s*(?:Sửa đổi|Bổ sung|Bãi bỏ|Thay thế)\b", re.IGNORECASE)
HEADING = re.compile(r"^\s*Điều\s+\d+[a-zđ]?\.\s*((?:Sửa đổi|Bổ sung|Bãi bỏ|Thay thế)\b.*)", re.I)
DOCUMENT_NUMBER = re.compile(r"\b\d+/\d{4}/[\wĐđ-]+", re.I)
SPLIT_SUFFIX = re.compile(r"\s*\(phần \d+/\d+\)$", re.I)


def amendment_heading(content: str) -> str:
    # Only the first heading line is authoritative for this shortcut. A body
    # fragment without its command may contain references to unrelated articles.
    match = HEADING.match(content.strip().split("\n", 1)[0])
    if not match:
        return ""
    return re.split('[“"]', match[1], maxsplit=1)[0].strip()


def article_key(path: str) -> str | None:
    match = ARTICLE.search(path)
    return match[1].lower() if match else None


def amendment_targets(content: str) -> set[str] | None:
    """Return targets only for explicit numbered '... Điều N như sau:' commands.

    Combined/split chunks retain their repeated command prefix. Global word
    substitutions, ranges, unusual formatting and other uncertain cases return
    None, which means include, never assume they do not affect the base rule.
    Article numbers in the quoted new provision are not amendment targets.
    """
    commands = list(COMMAND.finditer(content))
    if not commands:
        heading = amendment_heading(content)
        # Some documents put the operative command in the article heading.
        # Never use article numbers from inside the quoted new provision.
        matches = list(ARTICLE.finditer(heading))
        if not matches or any(re.match(r"\s*(?:,|[-–]|đến|và)\s*\d", heading[m.end() :]) for m in matches):
            return None
        return {m[1].lower() for m in matches}
    targets: set[str] = set()
    for index, command in enumerate(commands):
        end = commands[index + 1].start() if index + 1 < len(commands) else len(content)
        body = content[command.start() : end]
        preface, separator, _ = body.partition("như sau:")
        if not separator or len(preface) > 600:
            return None
        matches = list(ARTICLE.finditer(preface))
        if not matches:
            return None
        # 'Điều 5, 6' or an article range needs metadata/manual interpretation.
        if any(re.match(r"\s*(?:,|[-–]|đến|và)\s*\d", preface[m.end() :]) for m in matches):
            return None
        targets.update(m[1].lower() for m in matches)
    return targets


def select_amendments(
    passages: list[RetrievedChunk], base_paths: set[str], base_document_number: str | None = None
) -> list[RetrievedChunk]:
    """Discard only amendments whose explicit target articles are disjoint."""
    articles = {article_key(p) for p in base_paths}
    if not articles or None in articles:
        return passages
    groups: dict[str, list[RetrievedChunk]] = {}
    for passage in passages:
        groups.setdefault(SPLIT_SUFFIX.sub("", passage.structure_path), []).append(passage)
    result = []
    for passage in passages:
        heading_numbers = {n.casefold() for n in DOCUMENT_NUMBER.findall(amendment_heading(passage.content))}
        if (
            base_document_number
            and len(heading_numbers) == 1
            and base_document_number.casefold() not in heading_numbers
        ):
            continue  # an explicit amendment of another law, even if article numbers coincide
        targets = amendment_targets(passage.content)
        if targets is None and SPLIT_SUFFIX.search(passage.structure_path) and not COMMAND.search(passage.content):
            # A later token fragment can lack the repeated command. Inherit
            # scope only from explicit sibling commands of that same clause.
            siblings = groups[SPLIT_SUFFIX.sub("", passage.structure_path)]
            commands = [amendment_targets(p.content) for p in siblings if COMMAND.search(p.content)]
            if commands and all(c is not None for c in commands):
                targets = set().union(*commands)
        if targets is None or targets & articles:
            result.append(passage)
    return result


def amended_by(chunks: list[dict]) -> dict[str, list[str]]:
    """For each passage of a base document, the labels of the passages in the same context whose explicit command
    ('… Điều N như sau:') amends that article. 18/12 g2_034: the old Điều 24 of Nghị định 125/2020 and the decree
    replacing its khoản 6 sat side by side unmarked, and the answer quoted the old khoản 6. An uncertain scope marks
    nothing: the passage then reads as before."""
    marks: dict[str, list[str]] = {}
    for amending in chunks:
        targets = amendment_targets(amending.get("content") or "")
        if not targets:
            continue
        named = {n.casefold() for n in DOCUMENT_NUMBER.findall(amendment_heading(amending["content"]))}
        bases = {amending["amends_document_number"].casefold()} if amending.get("amends_document_number") else named
        if len(bases) != 1:
            continue
        for base in chunks:
            number = (base.get("document_number") or "").casefold()
            if (number in bases and number != (amending.get("document_number") or "").casefold()
                    and article_key(base.get("structure_path") or "") in targets
                    and amending["label"] not in marks.get(base["label"], [])):
                marks.setdefault(base["label"], []).append(amending["label"])
    return marks
