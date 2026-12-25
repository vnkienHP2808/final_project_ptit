"""Suggested metadata of a legal document read from its own text, for the upload form (21/12/2026).

Vietnamese legal documents open with a fixed header: the issuer and the national motto side by side, "Số: …" and
"Hà Nội, ngày … tháng … năm …", the type in capitals ("NGHỊ ĐỊNH") and the title below it. The last article says when
it takes effect ("Nghị định này có hiệu lực thi hành từ ngày …"). Everything here is a suggestion the reviewer checks
in the form: a field that cannot be read is left out, never guessed. No model is called.

A scanned PDF has no text: only the file name can be read then ("441_2026_ndcp_14122026.pdf"), and the answer says
that such a file cannot be ingested either (extract.py refuses it).
"""

import re
import unicodedata
from datetime import date, timedelta

TYPE_LINES = {
    "LUẬT": "luat",
    "NGHỊ ĐỊNH": "nghi_dinh",
    "THÔNG TƯ": "thong_tu",
    "NGHỊ QUYẾT": "nghi_quyet",
    "QUYẾT ĐỊNH": "quyet_dinh",
}
TYPE_WORDS = {
    "luat": "Luật",
    "nghi_dinh": "Nghị định",
    "thong_tu": "Thông tư",
    "nghi_quyet": "Nghị quyết",
    "quyet_dinh": "Quyết định",
    "van_ban_hop_nhat": "Văn bản hợp nhất",
}
ISSUERS = {
    "CHÍNH PHỦ": "Chính phủ",
    "QUỐC HỘI": "Quốc hội",
    "ỦY BAN THƯỜNG VỤ QUỐC HỘI": "Ủy ban Thường vụ Quốc hội",
    "UỶ BAN THƯỜNG VỤ QUỐC HỘI": "Ủy ban Thường vụ Quốc hội",
    "VĂN PHÒNG QUỐC HỘI": "Văn phòng Quốc hội",
    "THỦ TƯỚNG CHÍNH PHỦ": "Thủ tướng Chính phủ",
    "BỘ TÀI CHÍNH": "Bộ Tài chính",
    "TỔNG CỤC THUẾ": "Tổng cục Thuế",
    "CỤC THUẾ": "Cục Thuế",
    "NGÂN HÀNG NHÀ NƯỚC VIỆT NAM": "Ngân hàng Nhà nước Việt Nam",
}
# The issuer from the number's suffix when the header does not name it (consolidated texts have no issuer line).
SUFFIX_ISSUERS = [
    (re.compile(r"/VBHN-VPQH$"), "Văn phòng Quốc hội"),
    (re.compile(r"/VBHN-BTC$"), "Bộ Tài chính"),
    (re.compile(r"/NĐ-CP$"), "Chính phủ"),
    (re.compile(r"/NQ-CP$"), "Chính phủ"),
    (re.compile(r"/QĐ-TTg$"), "Thủ tướng Chính phủ"),
    (re.compile(r"/(?:TT|QĐ)-BTC$"), "Bộ Tài chính"),
    (re.compile(r"/UBTVQH\d+$"), "Ủy ban Thường vụ Quốc hội"),
    (re.compile(r"/QH\d+$"), "Quốc hội"),
    (re.compile(r"/(?:TCT|CT)-[A-ZĐ]+$"), None),  # Cục Thuế or Tổng cục Thuế: the header says which
]
SUFFIX_TYPES = [
    (re.compile(r"/VBHN-"), "van_ban_hop_nhat"),
    (re.compile(r"/NĐ-"), "nghi_dinh"),
    (re.compile(r"/TT-"), "thong_tu"),
    (re.compile(r"/NQ-|/NQ$"), "nghi_quyet"),
    (re.compile(r"/QĐ-"), "quyet_dinh"),
]
# Official letters: "5744/CT-CS", no year in the number.
LETTER_NUMBER = re.compile(r"^\d+/[A-ZĐ]+(?:-[A-ZĐ0-9]+)+$")

NUMBER = r"(\d+[a-z]?/(?:\d{4}/)?[A-ZĐa-zđ0-9]+(?:-[A-ZĐa-zđ0-9]+)*)"
NUMBER_LINE = re.compile(r"(?:^|\s|\|)(?:Luật |Nghị quyết |Pháp lệnh )?[Ss]ố(?: hiệu)?\s*:\s*" + NUMBER)
DAY = r"(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})"
PLACE_DATE = re.compile(r",\s*ngày\s+" + DAY)
PASSED_ON = re.compile(r"thông qua ngày\s+" + DAY)
THIS = r"(?:Luật|Nghị định|Thông tư|Nghị quyết|Quyết định|Pháp lệnh|Văn bản|Công văn) này"
TAKES_EFFECT = re.compile(
    THIS + r"\s+có hiệu lực(?:\s+thi hành)?(?:\s+kể)?\s+từ\s+ngày\s+" + DAY
    + r"(?:\s+đến\s+hết\s+ngày\s+" + DAY + r")?"
)
ON_SIGNING = re.compile(THIS + r"\s+có hiệu lực(?:\s+thi hành)?(?:\s+kể)?\s+từ\s+ngày\s+ký")
HEADER_END = re.compile(r"^(?:Căn cứ|Chương\s+[IVX\d]+|Điều\s+1\b|Kính gửi)", re.IGNORECASE)
NOISE = re.compile(r"^(?:\d+\s+)?CÔNG BÁO/|CÔNG BÁO/Số|^VĂN BẢN QUY PHẠM PHÁP LUẬT$|^_+$|^-+$")
MOTTO = re.compile(r"CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT\s*NAM|Độc lập\s*-\s*Tự do\s*-\s*Hạnh phúc")
SUBJECT = re.compile(r"^V/v\.?\s*:?\s*(.+)$")
# A line naming an issuing body; the last one above the number is the most specific ("BỘ TÀI CHÍNH" over "CỤC THUẾ").
ISSUER_LINE = re.compile(r"^(?:CHÍNH PHỦ|QUỐC HỘI|BỘ |Ủ?Y BAN|UỶ BAN|VĂN PHÒNG|THỦ TƯỚNG|TỔNG CỤC|CỤC |CHI CỤC|THUẾ |"
                         r"NGÂN HÀNG)")
# The effect clause sits under its heading; an amending text also quotes the effect sentences of the texts it amends.
EFFECT_HEADING = re.compile(r"Hiệu lực thi hành|Điều khoản thi hành|Hiệu lực và trách nhiệm thi hành|Tổ chức thực hiện|"
                            r"Hiệu lực|Điều khoản chuyển tiếp", re.IGNORECASE)

# File names of the official portals: "441_2026_ndcp_14122026-signed.pdf", "174_2025_ND-CP.pdf", "114_VBHN-VPQH.docx".
FILE_SUFFIXES = {
    "NDCP": "NĐ-CP", "ND-CP": "NĐ-CP", "TTBTC": "TT-BTC", "TT-BTC": "TT-BTC", "NQCP": "NQ-CP", "NQ-CP": "NQ-CP",
    "QDTTG": "QĐ-TTg", "QD-TTG": "QĐ-TTg", "QDBTC": "QĐ-BTC", "QD-BTC": "QĐ-BTC",
}
FILE_NUMBER = re.compile(r"^(\d+)[_-](\d{4})[_-](QH\d+|[A-Za-z]+(?:-[A-Za-z]+)?)(?:[_-](\d{8}))?", re.IGNORECASE)
FILE_VBHN = re.compile(r"^(\d+)[_-](VBHN-[A-Za-z]+)", re.IGNORECASE)


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _day(day: str, month: str, year: str) -> date | None:
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " "))


def header_lines(text: str) -> list[str]:
    """The lines before the legal bases ("Căn cứ …"), the first chapter or article: the header block."""
    lines = []
    for raw in _nfc(text).splitlines()[:80]:
        line = raw.replace("\xa0", " ").strip()
        if HEADER_END.match(line):
            break
        if line and not NOISE.search(line):
            lines.append(line)
    return lines


def _cells(lines: list[str]) -> list[str]:
    """Table rows of a DOCX header ("CHÍNH PHỦ | CỘNG HÒA …") split into cells, the motto removed."""
    cells = []
    for line in lines:
        for cell in line.split("|"):
            cell = re.split(r"\s*CỘNG\s*H\s*[OÒ]\s*[AÀ]", MOTTO.sub("", cell))[0].strip(" -_")
            if cell:
                cells.append(cell)
    return cells


def _number(lines: list[str], text: str) -> str | None:
    for line in lines:
        if match := NUMBER_LINE.search(line):
            return match.group(1).rstrip(".,;")
    # A consolidated text puts "Số: 114/VBHN-VPQH" in its closing authentication block.
    if match := re.search(r"[Ss]ố\s*:\s*(\d+/VBHN-[A-ZĐ]+)", _nfc(text)):
        return match.group(1)
    return None


def _type(cells: list[str], number: str | None) -> str | None:
    if number:
        for pattern, doc_type in SUFFIX_TYPES:
            if pattern.search(number):
                return doc_type
    for cell in cells:
        if doc_type := TYPE_LINES.get(cell.upper().strip()):
            return doc_type
    if number and LETTER_NUMBER.match(number):
        return "cong_van"
    return None


def _issuer_case(line: str) -> str:
    """"CHI CỤC THUẾ KHU VỰC I" → "Chi cục Thuế khu vực I", "THUẾ TỈNH HÀ TĨNH" → "Thuế tỉnh Hà Tĩnh", the way the
    corpus writes tax offices."""
    key = re.sub(r"\s+", " ", line.upper()).strip(" .")
    if key in ISSUERS:
        return ISSUERS[key]
    offices = (("CHI CỤC THUẾ", "Chi cục Thuế"), ("TỔNG CỤC THUẾ", "Tổng cục Thuế"), ("CỤC THUẾ", "Cục Thuế"),
               ("THUẾ", "Thuế"))
    office = next((pair for pair in offices if key.startswith(pair[0])), None)
    if office is None:
        return key[:1] + key[1:].lower()
    written, rest = office[1], key[len(office[0]):].strip()
    if not rest:
        return written
    for place, place_written in (("TỈNH ", "tỉnh "), ("THÀNH PHỐ ", "Thành phố "), ("KHU VỰC ", "khu vực ")):
        if rest.startswith(place):
            name = rest[len(place):]
            name = name if place == "KHU VỰC " else " ".join(w.capitalize() for w in name.lower().split())
            return f"{written} {place_written}{name}"
    return f"{written} {rest[:1]}{rest[1:].lower()}"


def _issuer(cells: list[str], number: str | None) -> str | None:
    found = None
    for cell in cells[:8]:
        if NUMBER_LINE.search(cell) or TYPE_LINES.get(cell.upper().strip()) or SUBJECT.match(cell):
            break
        if cell.isupper() and ISSUER_LINE.match(re.sub(r"\s+", " ", cell.upper())):
            found = _issuer_case(cell)
    if found:
        return found
    if number:
        for pattern, issuer in SUFFIX_ISSUERS:
            if pattern.search(number):
                return issuer
    return None


def _sentence(words: str, keep_first: bool) -> str:
    """A title line in capitals ("THUẾ GIÁ TRỊ GIA TĂNG") in sentence case; mixed case is kept as written."""
    words = words.strip(" .")
    if words.isupper():
        words = words.lower()
        return words[:1].upper() + words[1:]
    return words if keep_first else words[:1].lower() + words[1:]


def _title(cells: list[str], doc_type: str | None, number: str | None) -> str | None:
    """The line(s) under the type line, prefixed with the type as the corpus writes titles ("Nghị định quy định …").
    An official letter's subject ("V/v hướng dẫn …", possibly over two lines) becomes "Về hướng dẫn …"."""
    for i, cell in enumerate(cells):
        if match := SUBJECT.match(cell):
            parts = [match.group(1)]
            for nxt in cells[i + 1:i + 3]:
                if PLACE_DATE.search(nxt) or NUMBER_LINE.search(nxt) or nxt.isupper() or not nxt[:1].islower():
                    break
                parts.append(nxt)
            return re.sub(r"\s+", " ", "Về " + " ".join(parts).strip(" .:"))
    for i, cell in enumerate(cells):
        line_type = TYPE_LINES.get(cell.upper().strip())
        if not line_type:
            continue
        parts = []
        for nxt in cells[i + 1:]:
            if PLACE_DATE.search(nxt) or NUMBER_LINE.search(nxt) or TYPE_LINES.get(nxt.upper().strip()):
                break
            if parts and nxt.isupper() != parts[-1].isupper():
                break  # one block: a capital title ("THUẾ GIÁ TRỊ GIA TĂNG") or a mixed-case one, not the next line
            parts.append(nxt)
            if len(" ".join(parts)) > 400:
                break
        if not parts:
            return None
        body = " ".join(parts)
        if line_type == "luat":
            title = "Luật " + _sentence(body, keep_first=True)
        else:
            title = TYPE_WORDS[line_type] + " " + _sentence(body, keep_first=False)
        if number and "/VBHN-" in number:
            title = "Văn bản hợp nhất " + title
        return re.sub(r"\s+", " ", title)
    return None


def _issued(lines: list[str], text: str, number: str | None) -> date | None:
    for line in lines:
        if match := PLACE_DATE.search(line):
            return _day(*match.groups())
    flat = _flat(_nfc(text))
    if number and "/VBHN-" in number:
        # authenticated at the end: "Hà Nội, ngày 20 tháng 5 năm 2026" in the closing block
        found = PLACE_DATE.findall(flat[-4000:])
        return _day(*found[-1]) if found else None
    if match := PASSED_ON.search(flat):
        return _day(*match.groups())
    return None


def headed_effect(flat: str) -> re.Match | None:
    """The effect sentence under its heading ("Điều 2. Hiệu lực thi hành. 1. Nghị định này có hiệu lực …")."""
    for match in TAKES_EFFECT.finditer(flat):
        if EFFECT_HEADING.search(flat[max(0, match.start() - 160):match.start()]):
            return match
    return None


def effect_clause(flat: str) -> re.Match | None:
    """The headed effect sentence, else the first one: an amending text quotes the effect sentences of the texts it
    amends before its own."""
    return headed_effect(flat) or TAKES_EFFECT.search(flat)


def _effect(text: str, doc_type: str | None, issued: date | None) -> tuple[date | None, date | None]:
    """(effective_from, effective_to). effective_to is exclusive as the corpus stores it: "đến hết ngày 31 tháng 12
    năm 2026" is 2027-01-01. An official letter applies from its date (the corpus does the same); a consolidated text
    gathers several effective dates, so none is suggested."""
    if doc_type == "cong_van":
        return issued, None
    if doc_type == "van_ban_hop_nhat":
        return None, None
    flat = _flat(_nfc(text))
    if match := effect_clause(flat):
        start = _day(*match.groups()[:3])
        last = _day(*match.groups()[3:]) if match.group(4) else None
        return start, (last + timedelta(days=1)) if last else None
    if ON_SIGNING.search(flat):
        return issued, None
    return None, None


def from_text(text: str, number_hint: str | None = None) -> dict:
    """Suggested fields of a document read from its text; fields that cannot be read are absent. `number_hint` (from
    the file name) stands in when the text carries no number."""
    lines = header_lines(text)
    cells = _cells(lines)
    number = _number(lines, text) or number_hint
    doc_type = _type(cells, number)
    issued = _issued(lines, text, number)
    effective_from, effective_to = _effect(text, doc_type, issued)
    fields = {
        "document_number": number,
        "document_type": doc_type,
        "title": _title(cells, doc_type, number),
        "issuer": _issuer(cells, number),
        "issued_date": issued,
        "effective_from": effective_from,
        "effective_to": effective_to,
    }
    return {name: value for name, value in fields.items() if value}


def from_filename(filename: str | None) -> dict:
    """What the official portals' file names carry: number, type, issuer, and sometimes the signing date."""
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", _nfc(filename or "")).strip()
    if match := FILE_VBHN.match(stem):
        number = f"{match.group(1)}/{match.group(2).upper()}"
        date_found = None
    elif match := FILE_NUMBER.match(stem):
        raw = match.group(3).upper()
        suffix = raw if raw.startswith("QH") else FILE_SUFFIXES.get(raw)
        if not suffix:
            return {}
        number = f"{match.group(1)}/{match.group(2)}/{suffix}"
        stamp = match.group(4)
        date_found = _day(stamp[:2], stamp[2:4], stamp[4:]) if stamp else None
        if date_found and date_found.year != int(match.group(2)):
            date_found = None
    else:
        return {}
    doc_type = next((t for p, t in SUFFIX_TYPES if p.search(number)), "luat" if "/QH" in number else None)
    issuer = next((i for p, i in SUFFIX_ISSUERS if p.search(number)), None)
    fields = {"document_number": number, "document_type": doc_type, "issuer": issuer, "issued_date": date_found}
    return {name: value for name, value in fields.items() if value}
