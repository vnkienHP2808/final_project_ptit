"""Parser for Vietnamese legal document structure: Chương > Mục > Điều > Khoản > Điểm."""

import re
from dataclasses import dataclass, field

CHAPTER = re.compile(r"^Chương\s+([IVXLCDM]+|\d+)\b\s*([.:])?\s*(.*)$", re.IGNORECASE)
SECTION = re.compile(r"^Mục\s+(\d+)\b\s*([.:])?\s*(.*)$", re.IGNORECASE)
ARTICLE = re.compile(r"^Điều\s+(\d+[a-zđ]?)\s*[.:]\s*(.*)$", re.IGNORECASE)
CLAUSE = re.compile(r"^(\d+)\.\s+(.*)$")
POINT = re.compile(r"^([a-zđ])\)\s+(.*)$")


def _heading_title(match: re.Match[str] | None) -> str | None:
    """Title of a Chương/Mục heading, or None when the line is ordinary text that merely starts with
    those words (e.g. "Mục 2 Chương II được bãi bỏ."). Titles are upper-case or follow "Mục 1." / "Mục 1:"."""
    if match is None:
        return None
    separator, rest = match.group(2), match.group(3).strip()
    if not rest or rest.isupper():
        return rest
    if separator and not rest.endswith((".", ";", ",")):
        return rest
    return None


@dataclass
class Point:
    letter: str
    text: str

    def render(self) -> str:
        return f"{self.letter}) {self.text}"


@dataclass
class Clause:
    number: str
    text: str
    points: list[Point] = field(default_factory=list)

    def lead(self) -> str:
        return f"{self.number}. {self.text}".rstrip()

    def full_text(self) -> str:
        return "\n".join([self.lead(), *(p.render() for p in self.points)])


@dataclass
class Article:
    number: str
    title: str
    chapter: str | None = None
    section: str | None = None
    body: str = ""
    clauses: list[Clause] = field(default_factory=list)

    def heading(self) -> str:
        return f"Điều {self.number}. {self.title}".rstrip(". ").rstrip() if self.title else f"Điều {self.number}."

    def full_text(self) -> str:
        parts = [self.heading()]
        if self.body:
            parts.append(self.body)
        parts.extend(c.full_text() for c in self.clauses)
        return "\n".join(parts)


@dataclass
class ParsedDocument:
    preamble: str
    articles: list[Article]


def _append(existing: str, line: str) -> str:
    return f"{existing}\n{line}" if existing else line


def parse_structure(text: str) -> ParsedDocument:
    lines = [line.strip() for line in text.splitlines()]
    preamble: list[str] = []
    articles: list[Article] = []
    chapter: str | None = None
    section: str | None = None
    pending_title: str | None = None  # "chapter" | "section" waiting for its title on the next line
    article: Article | None = None
    clause: Clause | None = None

    for line in lines:
        if not line:
            continue

        match = CHAPTER.match(line)
        if (title := _heading_title(match)) is not None:
            chapter = f"Chương {match.group(1)}"
            section = None
            if title:
                chapter = f"{chapter}. {title}"
                pending_title = None
            else:
                pending_title = "chapter"
            article, clause = None, None
            continue

        match = SECTION.match(line)
        if (title := _heading_title(match)) is not None:
            section = f"Mục {match.group(1)}"
            if title:
                section = f"{section}. {title}"
                pending_title = None
            else:
                pending_title = "section"
            article, clause = None, None
            continue

        if match := ARTICLE.match(line):
            article = Article(number=match.group(1), title=match.group(2).strip(), chapter=chapter, section=section)
            articles.append(article)
            clause = None
            pending_title = None
            continue

        if pending_title is not None:
            if pending_title == "chapter":
                chapter = f"{chapter}. {line}"
            else:
                section = f"{section}. {line}"
            pending_title = None
            continue

        if article is None:
            preamble.append(line)
            continue

        if match := CLAUSE.match(line):
            clause = Clause(number=match.group(1), text=match.group(2).strip())
            article.clauses.append(clause)
            continue

        if clause is not None and (match := POINT.match(line)):
            clause.points.append(Point(letter=match.group(1), text=match.group(2).strip()))
            continue

        # Continuation text: attach to the innermost open unit.
        if clause is not None:
            if clause.points:
                clause.points[-1].text = _append(clause.points[-1].text, line)
            else:
                clause.text = _append(clause.text, line)
        else:
            article.body = _append(article.body, line)

    return ParsedDocument(preamble="\n".join(preamble), articles=articles)
