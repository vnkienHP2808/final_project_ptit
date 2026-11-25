"""Parser for Vietnamese legal document structure: Chương > Mục > Điều > Khoản > Điểm, then Phụ lục.

Three rules keep text quoted from other documents out of the structure:
- Inside a quotation (“ ... ” spanning lines, as amending documents quote the new wording) nothing is
  parsed as a heading, article, clause or point.
- Article and clause numbers must follow on from the previous one ("Điều 34b" quoted inside Điều 1 of an
  amending decree is text, not an article); inserted articles ("Điều 5a" after "Điều 5") are accepted, and so
  is a jump that the next heading continues (a heading lost to a typo in the source must not drop the rest).
- The signature block ends the body. What follows is dropped, except appendices ("Phụ lục I", or "Mẫu số ..."
  forms after the signature), which become separate units and are never parsed as articles.
"""

import re
from dataclasses import dataclass, field

CHAPTER = re.compile(r"^Chương\s+([IVXLCDM]+|\d+)\b\s*([.:])?\s*(.*)$", re.IGNORECASE)
SECTION = re.compile(r"^Mục\s+(\d+)\b\s*([.:])?\s*(.*)$", re.IGNORECASE)
ARTICLE = re.compile(r"^Điều\s+(\d+[a-zđ]?)\s*[.:]\s*(.*)$", re.IGNORECASE)
# Older laws put "Điều 1" alone on its line with the title below; some sources drop the period ("Điều 29 Xử phạt").
ARTICLE_BARE = re.compile(r"^Điều\s+(\d+[a-zđ]?)$", re.IGNORECASE)
ARTICLE_LOOSE = re.compile(r"^Điều\s+(\d+[a-zđ]?)\s+(\S.*)$")
# A wrapped sentence can start with a reference ("Điều 19 Nghị định này..."): not a heading.
REFERENCE_START = re.compile(r"^(?:Nghị|Luật|Thông|Quyết|Bộ|Pháp|Nghị quyết|này|của|và|khoản|điểm|Chương|Mục)\b")
CLAUSE = re.compile(r"^(\d+)\.\s+(.*)$")
POINT = re.compile(r"^([a-zđ])\)\s+(.*)$")

# A heading alone on its line: "Phụ lục", "Phụ lục IA", "PHỤ LỤC 1", "PHỤ LỤC SỐ 02 (được bãi bỏ)".
# "Phụ lục I ban hành kèm theo Nghị định này." inside a sentence is not a heading.
APPENDIX = re.compile(
    r"^(?:PHỤ LỤC|Phụ lục)(?:\s+(?:SỐ|số)?\s*(?:[IVXLC]+[A-Z]?|\d+[A-Za-z]?))?(?:\s*\(được bãi bỏ\))?$"
)
FORM = re.compile(r"^Mẫu số\s*:?\s*\S+")
ATTACHED_TO = re.compile(r"^\((?:Kèm theo|Ban hành kèm theo|kèm theo)\b")
# Signature, recipients and the VBHN authentication block: the normative text is over.
CLOSING = re.compile(r"^(?:Nơi nhận\b|CHỦ TỊCH QUỐC HỘI$)|XÁC THỰC VĂN BẢN HỢP NHẤT")
# "TM. CHÍNH PHỦ", "KT. BỘ TRƯỞNG": an upper-case line (checked separately, accents are outside [A-Z]).
SIGNATURE = re.compile(r"^(?:TM|KT|TL|TUQ|Q)\.\s+\S")
LETTER_END = re.compile(r"^Nơi nhận\s*:")
# An issuer name alone on a line closes the body only right above a signature line; it also appears as a
# gazette section header ("PHẦN VĂN BẢN QUY PHẠM PHÁP LUẬT / BỘ TÀI CHÍNH").
ISSUER = re.compile(r"^(?:VĂN PHÒNG QUỐC HỘI|BỘ TÀI CHÍNH|CHÍNH PHỦ|QUỐC HỘI)$")
# A blank form (declaration, notice, report template): national motto at its top, numbered fields, or "MẪU" in
# the title, unless the title announces explanations that are worth retrieving.
FORM_HEADER = re.compile(r"CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM|\[0?1\].{0,200}\[0?2\]", re.DOTALL)
FORM_TITLE = re.compile(r"\bMẪU\b")
EXPLANATORY_TITLE = re.compile(r"GIẢI THÍCH|PHƯƠNG PHÁP|HƯỚNG DẪN|DANH MỤC HÀNG")
_ARTICLE_NUMBER = re.compile(r"(\d+)([a-zđ]?)", re.IGNORECASE)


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


def _is_upper_text(line: str) -> bool:
    return any(c.isalpha() for c in line) and line == line.upper()


def article_follows(previous: str | None, number: str) -> bool:
    """True when `number` can be the article after `previous`: the next number, or an inserted article
    with a letter suffix (5 -> 5a -> 5b -> 6)."""
    if previous is None:
        return True
    prev_match, new_match = _ARTICLE_NUMBER.fullmatch(previous), _ARTICLE_NUMBER.fullmatch(number)
    if prev_match is None or new_match is None:
        return False
    prev_n, prev_s = int(prev_match.group(1)), prev_match.group(2).lower()
    new_n, new_s = int(new_match.group(1)), new_match.group(2).lower()
    if new_n == prev_n + 1 and not new_s:
        return True
    return new_n == prev_n and bool(new_s) and new_s > prev_s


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
    inferred: bool = False  # the "Điều N." label was lost in extraction; number deduced from its neighbours

    def heading(self) -> str:
        return f"Điều {self.number}. {self.title}".rstrip(". ").rstrip() if self.title else f"Điều {self.number}."

    def full_text(self) -> str:
        parts = [self.heading()]
        if self.body:
            parts.append(self.body)
        parts.extend(c.full_text() for c in self.clauses)
        return "\n".join(parts)


@dataclass
class Appendix:
    label: str  # "Phụ lục I", "Mẫu số: 01/TB-ĐĐKD"
    title: str = ""  # upper-case lines right after the label
    attached_to: str = ""  # "(Kèm theo Nghị định số ...)"
    body: str = ""

    def heading(self) -> str:
        return f"{self.label}. {self.title}" if self.title else self.label

    @property
    def is_form(self) -> bool:
        """Blank forms are stored but not retrieved: their text is field labels and dotted lines."""
        if FORM.match(self.label) or FORM.match(self.body):
            return True
        if FORM_HEADER.search(f"{self.attached_to}\n{self.body}"[:400]):
            return True
        return bool(FORM_TITLE.search(self.title)) and not EXPLANATORY_TITLE.search(self.title)

    def full_text(self) -> str:
        return "\n".join(part for part in (self.heading(), self.attached_to, self.body) if part)


@dataclass
class ParsedDocument:
    preamble: str
    articles: list[Article]
    appendices: list[Appendix] = field(default_factory=list)


def _append(existing: str, line: str) -> str:
    return f"{existing}\n{line}" if existing else line


def _continue(article: Article, clause: Clause | None, line: str) -> None:
    """Continuation text (including text quoted from an amended document): attach to the innermost open unit."""
    if clause is not None:
        if clause.points:
            clause.points[-1].text = _append(clause.points[-1].text, line)
        else:
            clause.text = _append(clause.text, line)
    else:
        article.body = _append(article.body, line)


def _next_line(lines: list[str], index: int) -> str:
    for line in lines[index + 1 :]:
        if line:
            return line
    return ""


def _number(value: str) -> tuple[int, str]:
    match = _ARTICLE_NUMBER.fullmatch(value)
    return (int(match.group(1)), match.group(2).lower()) if match else (-1, "")


@dataclass
class _Scan:
    """Pass 1 over the lines: decisions that need to look ahead."""

    articles: dict[int, tuple[str, str | None, bool]]  # heading line -> (number, title or None if below, inferred)
    quoted: list[bool]  # line lies inside a quotation
    next_clause: list[str | None]  # number of the next unquoted clause line within the same article
    next_article_after: list[int | None]  # index of the next real article heading after each line


def _is_heading_line(line: str) -> bool:
    return bool(CHAPTER.match(line) or SECTION.match(line)) or _is_upper_text(line)


def _candidate(line: str) -> tuple[str, str | None, str] | None:
    """(number, title, kind) when the line looks like an article heading."""
    if m := ARTICLE.match(line):
        return m.group(1), m.group(2).strip(), "strict"
    if m := ARTICLE_BARE.match(line):
        return m.group(1), None, "bare"
    if (m := ARTICLE_LOOSE.match(line)) and m.group(2)[0].isupper() and not REFERENCE_START.match(m.group(2)):
        return m.group(1), m.group(2).strip(), "loose"
    return None


def _looks_like_lost_heading(lines: list[str], index: int) -> bool:
    line = lines[index]
    if len(line) > 200 or line.endswith((".", ";", ",", ":")) or _is_upper_text(line) or not line[0].isupper():
        return False
    if any(rx.match(line) for rx in (CLAUSE, POINT, CHAPTER, SECTION, ARTICLE, ARTICLE_BARE, ARTICLE_LOOSE)):
        return False
    following = CLAUSE.match(_next_line(lines, index))
    return following is not None and following.group(1) == "1"


def _scan(lines: list[str]) -> _Scan:
    candidates = [(i, c) for i, line in enumerate(lines) if (c := _candidate(line))]
    reliable = [(i, c) for i, c in candidates if c[2] != "loose"]
    following = {i: reliable[k + 1][1][0] if k + 1 < len(reliable) else None for k, (i, _) in enumerate(reliable)}
    found = dict(candidates)
    quoted = [False] * len(lines)
    accepted: dict[int, tuple[str, str | None, bool]] = {}
    previous: str | None = None
    depth = 0
    for i, line in enumerate(lines):
        quoted[i] = depth > 0
        depth = max(0, depth + line.count("“") - line.count("”"))
        if i not in found:
            continue
        number, title, kind = found[i]
        if kind == "loose":
            # Only where it continues the sequence exactly, outside quotations.
            ok = not quoted[i] and previous is not None and article_follows(previous, number)
        elif quoted[i]:
            # An unclosed quotation ends at the next article in sequence; only Điều 1 can open the body.
            expected = (_number(previous)[0] + 1, "") if previous is not None else (1, "")
            ok = _number(number) == expected
        else:
            nxt = following.get(i)
            # A defect in the source breaks the sequence once: accept a forward jump when the next heading
            # continues from it. A lone quoted "Điều 34b." stays text.
            if previous is None:
                # The body opens with Điều 1, or the text is an excerpt starting at the article, or the next
                # heading continues it. An official letter quoting a lone "Điều 23. ..." has no articles.
                opens = (
                    _number(number)[0] == 1
                    or all(_is_heading_line(line) for line in lines[:i] if line)
                    or (nxt is not None and article_follows(number, nxt))
                )
            ok = (opens if previous is None else article_follows(previous, number)) or (
                previous is not None
                and _number(number)[0] > _number(previous)[0]
                and nxt is not None
                and article_follows(number, nxt)
            )
        if ok:
            accepted[i] = (number, title, False)
            previous = number
            depth = 0

    # An article whose "Điều N." label was lost (Word auto-numbering, PDF extraction): between Điều n and Điều n+2,
    # a short title line followed by a restarting "1." clause is Điều n+1.
    ordered = sorted(accepted)
    for a, b in zip(ordered, ordered[1:], strict=False):
        (na, sa), (nb, sb) = _number(accepted[a][0]), _number(accepted[b][0])
        if sa or sb or nb != na + 2:
            continue
        seen_clause = False
        for i in range(a + 1, b):
            if quoted[i] or not lines[i]:
                continue
            if seen_clause and _looks_like_lost_heading(lines, i):
                accepted[i] = (str(na + 1), lines[i], True)
                break
            seen_clause = seen_clause or bool(CLAUSE.match(lines[i]))

    next_clause: list[str | None] = [None] * len(lines)
    next_article_after: list[int | None] = [None] * len(lines)
    upcoming_clause: str | None = None
    upcoming_article: int | None = None
    for i in range(len(lines) - 1, -1, -1):
        next_clause[i] = upcoming_clause
        next_article_after[i] = upcoming_article
        if i in accepted:
            upcoming_clause, upcoming_article = None, i
        elif not quoted[i] and (m := CLAUSE.match(lines[i])):
            upcoming_clause = m.group(1)
    return _Scan(accepted, quoted, next_clause, next_article_after)


def _clause_follows(previous: str | None, number: str, next_number: str | None) -> bool:
    expected = int(previous) + 1 if previous else 1
    value = int(number)
    if value == expected:
        return True
    # A clause whose number was lost in extraction: accept the jump when the next clause continues from it.
    return value > expected and next_number is not None and int(next_number) == value + 1


def _closes(line: str) -> bool:
    return bool(CLOSING.search(line)) or (bool(SIGNATURE.match(line)) and _is_upper_text(line))


def _is_closing(lines: list[str], index: int, scan: _Scan) -> bool:
    line = lines[index]
    if _closes(line):
        pass
    elif ISSUER.match(line) and _closes(_next_line(lines, index)):
        pass  # "VĂN PHÒNG QUỐC HỘI" above "Số: .../VBHN-VPQH | XÁC THỰC VĂN BẢN HỢP NHẤT"
    else:
        return False
    # Not a signature when the body goes on: a real article follows before any appendix heading.
    nxt = scan.next_article_after[index]
    if nxt is None:
        return True
    return any(APPENDIX.match(lines[j]) for j in range(index + 1, nxt))


def _starts_appendix(lines: list[str], index: int, after_body: bool, scan: _Scan) -> bool:
    line = lines[index]
    following = _next_line(lines, index)
    if APPENDIX.match(line):
        if after_body:
            return True
        # Without a signature before it, require what a real appendix heading is followed by, and no real
        # article after it (a form quoted inside an article).
        heading_like = _is_upper_text(following) or bool(ATTACHED_TO.match(following))
        return heading_like and scan.next_article_after[index] is None
    return after_body and bool(FORM.match(line)) and bool(ATTACHED_TO.match(following))


def parse_structure(text: str) -> ParsedDocument:
    lines = [line.strip() for line in text.splitlines()]
    scan = _scan(lines)
    preamble: list[str] = []
    articles: list[Article] = []
    appendices: list[Appendix] = []
    chapter: str | None = None
    section: str | None = None
    pending_title: str | None = None  # "chapter" | "section" | "article" waiting for its title on the next line
    article: Article | None = None
    clause: Clause | None = None
    closed = False  # signature block seen: the body is over
    appendix: Appendix | None = None

    for index, line in enumerate(lines):
        if not line:
            continue

        after_body = closed or appendix is not None
        if articles and (after_body or not scan.quoted[index]) and _starts_appendix(lines, index, after_body, scan):
            appendix = Appendix(label=line)
            appendices.append(appendix)
            article, clause = None, None
            continue

        if appendix is not None:
            if not appendix.body and not appendix.attached_to and _is_upper_text(line):
                appendix.title = f"{appendix.title} {line}".strip()
            elif not appendix.body and not appendix.attached_to and ATTACHED_TO.match(line):
                appendix.attached_to = line
            else:
                appendix.body = _append(appendix.body, line)
            continue

        if closed:
            continue  # signature, recipients, authentication block
        if not articles and LETTER_END.match(line) and preamble:
            # An official letter has no articles: its recipients list and signature end the useful text.
            closed = True
            continue
        if articles and _is_closing(lines, index, scan):
            closed = True
            article, clause = None, None
            continue

        if index in scan.articles:
            number, title, inferred = scan.articles[index]
            if pending_title is not None and inferred:
                pending_title = None
            article = Article(number=number, title=title or "", chapter=chapter, section=section, inferred=inferred)
            articles.append(article)
            clause = None
            pending_title = "article" if title is None else None
            continue

        if scan.quoted[index] and article is not None:
            _continue(article, clause, line)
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

        if pending_title == "article":
            pending_title = None
            if article is not None and not CLAUSE.match(line):
                article.title = line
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

        match = CLAUSE.match(line)
        previous = article.clauses[-1].number if article.clauses else None
        if match and _clause_follows(previous, match.group(1), scan.next_clause[index]):
            clause = Clause(number=match.group(1), text=match.group(2).strip())
            article.clauses.append(clause)
            continue

        if clause is not None and (match := POINT.match(line)):
            clause.points.append(Point(letter=match.group(1), text=match.group(2).strip()))
            continue

        _continue(article, clause, line)

    return ParsedDocument(preamble="\n".join(preamble), articles=articles, appendices=appendices)
