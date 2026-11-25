"""Audit the legal corpus before ingestion: does each file contain the document its metadata describes, is the
extracted text clean, and does the parser produce sound structure and chunks?

    uv run python scripts/audit_corpus.py --corpus "C:/Đồ_án/Tailieu/du_lieu_phap_luat" [--cache DIR] [--workers 4]

Reads `catalog.json` (run build_catalog.py first), writes `KIEM_DINH_DU_LIEU.md` and `audit.json` into the corpus
folder. Exit code 1 when a gate fails. Only documents marked `ingest` are audited.
"""

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

MOJIBAKE = re.compile(r"Ã[\x80-\xbf]|Æ°|Ä‘|á»|áº")
CID = re.compile(r"\(cid:\d+\)")
CONG_BAO = re.compile(r"CÔNG BÁO/Số")
BLANK_NUMBER = re.compile(r"Số\s*:\s*(?:/|[A-ZĐÀ-Ỹa-zđà-ỹ][^\d\n]{0,40}ngày\s+tháng)", re.IGNORECASE)
TITLE_STOPWORDS = {
    "về",
    "của",
    "và",
    "các",
    "một",
    "số",
    "điều",
    "theo",
    "quy",
    "định",
    "việc",
    "đối",
    "với",
    "trong",
    "tại",
    "năm",
    "ngày",
    "tháng",
    "chính",
    "phủ",
    "văn",
    "bản",
    "hợp",
    "nhất",
    "luật",
    "nghị",
    "thông",
    "tư",
    "công",
}

# Gates: an issue code listed here fails the audit.
BLOCKING = {
    "extract_failed",
    "empty_text",
    "mojibake",
    "number_not_found",
    "no_articles",
    "empty_chunk",
    "chunk_too_long",
    "duplicate_text",
    "issued_date_mismatch",
}
HEADER_DATE = re.compile(r"ngày\s*([\d\s]{1,5})\s*tháng\s*([\d\s]{1,5})\s*năm\s*(\d{4})")
HEADER_END = re.compile(r"\n(?:Căn cứ|Kính gửi|Điều 1)")


def _header_date(text: str) -> str | None:
    """Signing date in the header ("Hà Nội, ngày 0 8 tháng 1 0 năm 2026"), before the legal bases."""
    end = HEADER_END.search(text[:3000])
    match = HEADER_DATE.search(text[: end.start() if end else 1500])
    if not match:
        return None
    day, month = (re.sub(r"\s", "", g) for g in match.group(1, 2))
    try:
        return date(int(match.group(3)), int(month), int(day)).isoformat()
    except ValueError:
        return None


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _number_pattern(number: str) -> re.Pattern[str]:
    """'123/2020/NĐ-CP' also matches '123/2020/ND-CP', '123 /2020/NĐ - CP' and a missing year for letters."""
    head = re.sub(r"\s*\(.*?\)\s*$", "", number).strip()
    parts = re.split(r"([/-])", head)
    pieces = []
    for part in parts:
        if part in "/-":
            pieces.append(r"\s*" + re.escape(part) + r"\s*")
        else:
            # Some PDFs print every digit of the number in its own box: "7 4 7 9 /CT-QLNT".
            chars = [re.escape(c).replace("Đ", "[ĐD]").replace("đ", "[đd]") for c in part]
            pieces.append(r"\s?".join(chars) if part.isdigit() else "".join(chars))
    return re.compile("".join(pieces), re.IGNORECASE)


def _date_pattern(value: str) -> re.Pattern[str]:
    d = date.fromisoformat(value)
    day = r"0?\s?" + r"\s?".join(str(d.day))
    month = r"0?\s?" + r"\s?".join(str(d.month))
    return re.compile(
        rf"ngày\s*{day}\s*tháng\s*{month}\s*năm\s*{d.year}|\b{day}\s*[/.-]\s*{month}\s*[/.-]\s*{d.year}\b",
        re.IGNORECASE,
    )


def _title_words(title: str) -> list[str]:
    words = re.findall(r"\w+", _norm(title).lower())
    return [w for w in words if w not in TITLE_STOPWORDS and not w.isdigit() and len(w) > 1][:12]


def audit_one(item: dict) -> dict:
    from app.services.ingestion.chunk import chunk_articles
    from app.services.ingestion.clean import clean_legal_text
    from app.services.ingestion.extract import extract_text
    from app.services.ingestion.structure import parse_structure

    entry, corpus, cache = item["entry"], Path(item["corpus"]), item["cache"]
    out: dict = {
        "key": entry["key"],
        "number": entry["document_number"],
        "group": entry["group"],
        "type": entry["document_type"],
        "file": entry["file"],
        "issues": [],
        "stats": {},
    }

    def issue(code: str, message: str) -> None:
        out["issues"].append({"code": code, "message": message})

    cached = Path(cache) / (entry["key"].replace("/", "_") + ".txt") if cache else None
    try:
        if cached and cached.exists():
            raw = cached.read_text(encoding="utf-8")
        else:
            raw = extract_text(corpus / entry["file"])
            if cached:
                cached.write_text(raw, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        issue("extract_failed", repr(exc)[:200])
        return out
    text = clean_legal_text(raw)
    out["stats"]["chars"] = len(text)
    out["text_sha"] = hashlib.sha256(re.sub(r"\s+", " ", text).encode()).hexdigest()
    head = text[:6000]

    if len(text) < 300:
        issue("empty_text", f"chỉ có {len(text)} ký tự sau khi làm sạch")
    if (bad := len(MOJIBAKE.findall(text))) > 5:
        issue("mojibake", f"{bad} chuỗi lỗi mã hóa (ví dụ 'Ã', 'á»')")
    if (cid := len(CID.findall(text))) > 0:
        issue("cid_glyphs", f"{cid} ký tự (cid:..) không giải mã được")
    if (repl := text.count("\ufffd")) > 0:
        issue("replacement_chars", f"{repl} ký tự '\\ufffd'")
    if CONG_BAO.search(text):
        issue("cong_bao_left", f"còn {len(CONG_BAO.findall(text))} dòng đầu trang Công báo")
    pages = (entry["snapshot"].get("file_check") or {}).get("pages")
    pages = int(pages) if str(pages).isdigit() else None
    if pages and len(text) / pages < 400:
        issue("thin_pages", f"{len(text) / pages:.0f} ký tự/trang: có thể nhiều trang là ảnh quét")

    # Does the file contain the document the metadata describes?
    number = entry["snapshot"].get("document_number") or entry["document_number"]
    if not _number_pattern(number).search(text):
        if entry["document_type"] == "cong_van" and BLANK_NUMBER.search(head):
            issue("number_blank_in_pdf", "bản PDF để trống ô Số (bản trước khi ký); số lấy từ trang nguồn")
        else:
            issue("number_not_found", f"không thấy số hiệu {number} trong văn bản")
    elif not _number_pattern(number).search(head) and entry["document_type"] != "van_ban_hop_nhat":
        # A consolidated text carries its own number only in the authentication block at its end.
        issue("number_only_late", "số hiệu chỉ xuất hiện sau 6.000 ký tự đầu (có thể chỉ là trích dẫn)")
    header_date = _header_date(text) if entry["document_type"] != "van_ban_hop_nhat" else None
    if entry.get("issued_date") and header_date and header_date != entry["issued_date"]:
        issue("issued_date_mismatch", f"văn bản ghi ngày {header_date}, metadata ghi {entry['issued_date']}")
    elif entry.get("issued_date") and not _date_pattern(entry["issued_date"]).search(text):
        if BLANK_NUMBER.search(head):
            issue("date_blank_in_pdf", "bản PDF để trống ngày ký; ngày lấy từ trang nguồn")
        else:
            issue("issued_date_not_found", f"không thấy ngày ban hành {entry['issued_date']} trong văn bản")
    words = _title_words(entry["title"])
    if words:
        lowered = text[:20000].lower()
        hit = sum(1 for w in words if w in lowered) / len(words)
        out["stats"]["title_match"] = round(hit, 2)
        if hit < 0.6:
            issue("title_mismatch", f"chỉ {hit:.0%} từ khóa tiêu đề có trong phần đầu văn bản")

    doc = parse_structure(text)
    chunks = chunk_articles(doc)
    numbers = [a.number for a in doc.articles]
    out["stats"].update(
        articles=len(numbers),
        appendices=len(doc.appendices),
        forms=sum(a.is_form for a in doc.appendices),
        chunks=sum(c.level == "khoan" for c in chunks),
        form_chunks=sum(c.level == "bieu_mau" for c in chunks),
    )
    if entry["document_type"] != "cong_van":
        if not numbers:
            issue("no_articles", "văn bản quy phạm nhưng không nhận được Điều nào")
        else:
            gaps, prev = [], 0
            for n in numbers:
                value = int(re.match(r"\d+", n).group(0))
                if value > prev + 1:
                    gaps.append(f"{prev}->{n}")
                prev = value
            if gaps:
                issue("article_gaps", "số Điều nhảy: " + ", ".join(gaps[:8]))
            if numbers[0] != "1" and entry["document_type"] != "van_ban_hop_nhat":
                issue("first_article_not_1", f"Điều đầu tiên là {numbers[0]}")
        body = sum(len(a.full_text()) for a in doc.articles)
        if doc.articles and len(doc.preamble) > max(4000, body):
            issue("large_preamble", f"phần trước Điều 1 dài {len(doc.preamble)} ký tự (> phần thân)")
    retrieved = [c for c in chunks if c.level == "khoan"]
    if not retrieved:
        issue("no_retrievable_chunks", "không có chunk nào được truy xuất")
    for c in chunks:
        body = c.content.split("\n", 1)[1] if "\n" in c.content else c.content
        if c.level != "dieu" and len(body.strip()) < 20 and "bãi bỏ" not in c.content:
            issue("empty_chunk", f"chunk gần như rỗng tại {c.structure_path}")
            break
    if any(c.token_count > 1000 for c in retrieved):
        issue("chunk_too_long", "có chunk vượt 1000 token")
    if retrieved:
        tokens = sorted(c.token_count for c in retrieved)
        out["stats"]["tokens_median"] = tokens[len(tokens) // 2]
        out["stats"]["tiny_chunks"] = sum(t < 60 for t in tokens)
    out["shingles"] = sorted({hash(" ".join(w)) for w in _ngrams(re.findall(r"\w+", text.lower()), 8)})[:4000]
    return out


def _ngrams(words: list[str], n: int):
    return (tuple(words[i : i + n]) for i in range(0, max(0, len(words) - n + 1), 3))


def cross_checks(results: list[dict]) -> None:
    by_sha: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        if "text_sha" in r:
            by_sha[r["text_sha"]].append(r)
    for same in by_sha.values():
        for r in same[1:]:
            r["issues"].append({"code": "duplicate_text", "message": f"nội dung trùng hệt {same[0]['number']}"})
    # Near duplicates among official letters (same answer published twice under different numbers).
    letters = [r for r in results if r["type"] == "cong_van" and r.get("shingles")]
    sets = [(r, set(r["shingles"])) for r in letters]
    for i, (a, sa) in enumerate(sets):
        for b, sb in sets[i + 1 :]:
            if not sa or not sb:
                continue
            jaccard = len(sa & sb) / len(sa | sb)
            if jaccard > 0.8 and a.get("text_sha") != b.get("text_sha"):
                b["issues"].append({"code": "near_duplicate", "message": f"giống {a['number']} ({jaccard:.0%})"})


def render(results: list[dict], as_of: str) -> str:
    counts = Counter(i["code"] for r in results for i in r["issues"])
    failing = [r for r in results if any(i["code"] in BLOCKING for i in r["issues"])]
    lines = [
        "# Kiểm định dữ liệu kho văn bản",
        "",
        f"Sinh bởi `AI_service/scripts/audit_corpus.py` trên `catalog.json` (hiệu lực tính đến {as_of}). "
        "Mục **chặn** phải về 0 trước khi nạp kho; mục khác là cảnh báo cần xem.",
        "",
        f"- Văn bản kiểm định: {len(results)}",
        f"- Văn bản dính lỗi chặn: **{len(failing)}**",
        f"- Chunk truy xuất: {sum(r['stats'].get('chunks', 0) for r in results)}, "
        f"chunk biểu mẫu (không truy xuất): {sum(r['stats'].get('form_chunks', 0) for r in results)}",
        "",
        "| Mã | Chặn | Số văn bản |",
        "|---|---|---|",
    ]
    for code, n in counts.most_common():
        lines.append(f"| `{code}` | {'có' if code in BLOCKING else ''} | {n} |")
    for code, _ in counts.most_common():
        lines += ["", f"## `{code}`", ""]
        for r in results:
            for i in r["issues"]:
                if i["code"] == code:
                    lines.append(f"- `{r['group']}` **{r['number']}** ({r['file']}): {i['message']}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=None, help="folder caching extracted text between runs")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    catalog = json.loads((args.corpus / "catalog.json").read_text(encoding="utf-8"))
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
    items = [
        {"entry": e, "corpus": str(args.corpus), "cache": str(args.cache) if args.cache else None}
        for e in catalog["entries"]
        if e["ingest"]
    ]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(audit_one, items, chunksize=4))
    cross_checks(results)
    for r in results:
        r.pop("shingles", None)
    (args.corpus / "audit.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.corpus / "KIEM_DINH_DU_LIEU.md").write_text(render(results, catalog["as_of"]), encoding="utf-8")
    failing = sum(any(i["code"] in BLOCKING for i in r["issues"]) for r in results)
    print(f"{len(results)} documents audited, {failing} with blocking issues")
    print(Counter(i["code"] for r in results for i in r["issues"]).most_common())
    return 1 if failing else 0


if __name__ == "__main__":
    raise SystemExit(main())
