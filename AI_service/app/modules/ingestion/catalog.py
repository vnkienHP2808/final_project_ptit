"""Normalize the legal corpus manifests into one catalog before ingestion.

The corpus (`du_lieu_phap_luat/`) was collected folder by folder, so its manifests disagree on field
names and value sets: `status_today` vs the DB lifecycle `status`, `tax_area`/`topic` vs `tax_types`,
document numbers written `NĐ` or `ND`, relations stored as free-text numbers. This module maps every
manifest entry to the shape of `legal_documents`, resolves relations against the corpus and reports
problems that would make retrieval wrong (an expired text without `effective_to` is served as current
law). Manifests are only read, never rewritten.
"""

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

from app import tax_codes

Severity = Literal["error", "warning", "info"]
Validity = Literal["in_force", "partially_expired", "expired", "not_yet_in_force", "reference", "unknown"]

STATUS_MAP: dict[str, Validity] = {
    "con_hieu_luc": "in_force",
    "con_hieu_luc_da_sua_doi": "in_force",
    "con_hieu_luc_chua_cap_nhat": "in_force",
    "het_hieu_luc_mot_phan": "partially_expired",
    "het_hieu_luc": "expired",
    "chua_hieu_luc": "not_yet_in_force",
    "chua_co_hieu_luc": "not_yet_in_force",
    "tham_khao": "reference",
}
DOCUMENT_TYPES = {"luat", "nghi_dinh", "thong_tu", "nghi_quyet", "van_ban_hop_nhat", "cong_van", "quyet_dinh"}
# Codes implied by the manifest `tax_area` (group B); keywords in the title add the rest (app/tax_codes.py).
TAX_AREA_MAP: dict[str, list[str]] = {
    "GTGT": ["VAT"],
    "TNDN": ["CIT"],
    "TNCN": ["PIT"],
    "TTDB": ["SCT"],
    "ho_kinh_doanh": ["HKD", "PIT", "VAT"],
    "quan_ly_thue": ["TAX_ADMIN"],
    "khac": [],
}
# Folder defaults: codes every document of the folder carries, and topic labels kept for filtering later.
FOLDER_PROFILES: dict[str, dict[str, list[str]]] = {
    "nhom_A1_cong_van_gtgt": {"tax_types": ["VAT"], "topics": ["gtgt"]},
    "nhom_A2_cong_van_hoa_don": {"tax_types": ["INVOICE"], "topics": ["hoa_don"]},
    "nhom_C_ke_toan": {"tax_types": ["ACCOUNTING"], "topics": ["ke_toan"]},
}
OFFICIAL_PROVENANCE = {"chinh_thuc", "cong_bao_pdf"}
OFFICIAL_DOMAINS = ("chinhphu.vn", "gdt.gov.vn", "mof.gov.vn", "quochoi.vn", "vbpl.vn", "moj.gov.vn")

_NUMBER_RE = re.compile(r"\d+[a-z]?/(?:\d{4}/)?[A-ZĐa-z0-9]+(?:-[A-ZĐa-z0-9]+)*")
_YEAR_HINT_RE = re.compile(r"\((\d{4})\)")


# ----------------------------------------------------------------------------- document numbers


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def extract_number(text: str | None) -> str | None:
    """First document number in free text such as 'Luật ... số 48/2024/QH15 (ngoài thư mục)'."""
    if not text:
        return None
    match = _NUMBER_RE.search(_nfc(text))
    return match.group(0) if match else None


def number_key(raw: str) -> str:
    """Matching key: `Đ`→`D`, upper case, no spaces. A '(YYYY)' hint is kept for consolidated texts
    (VBHN numbers restart every year, so 01/VBHN-VPQH of 2016 and of 2023 are different documents)."""
    text = _nfc(raw).strip()
    year = _YEAR_HINT_RE.search(text)
    base = extract_number(text) or re.sub(r"\(.*?\)", "", text)
    key = re.sub(r"\s+", "", base).replace("Đ", "D").replace("đ", "d").upper()
    if year and "VBHN" in key:
        key = f"{key}@{year.group(1)}"
    return key


# ----------------------------------------------------------------------------- data classes


@dataclass
class Issue:
    severity: Severity
    code: str
    message: str
    document_number: str | None = None
    group: str | None = None


@dataclass
class Relation:
    source_key: str
    relation_type: Literal["replaces", "amends"]
    target_key: str
    resolved: bool  # both ends are in the catalog, so the relation can be stored in legal_document_relations
    declared_in: str  # document_number of the manifest entry that declared it
    affected_paths: list[str] = field(default_factory=list)


@dataclass
class CatalogEntry:
    key: str
    document_number: str
    title: str
    document_type: str
    issuer: str | None
    issued_date: date | None
    effective_from: date | None
    effective_to: date | None
    effective_from_derived: bool
    validity: Validity
    raw_status: str | None
    tax_types: list[str]
    topics: list[str]
    provenance: Literal["official", "reference", "unknown"]
    group: str
    file: str  # relative to the corpus root, forward slashes
    file_format: str
    legal_bases: list[str] = field(default_factory=list)
    stale_bases: list[str] = field(default_factory=list)  # legal bases in the corpus that are no longer in force
    effective_to_derived: bool = False
    excluded: bool = False  # the manifest marks it `preferred: false` (another copy or the VBHN is used)
    ingest: bool = True
    skip_reason: str | None = None
    snapshot: dict[str, Any] = field(default_factory=dict)  # untouched manifest entry -> metadata_snapshot
    issues: list[Issue] = field(default_factory=list, repr=False)

    def block(self, reason: str) -> None:
        if self.ingest:
            self.ingest = False
            self.skip_reason = reason

    def problem(self, severity: Severity, code: str, message: str) -> None:
        """Record an issue; an error blocks ingestion. The manifest already excludes an entry marked
        `preferred: false`, so its problems are only informational."""
        if severity == "error":
            self.block(code)
        if self.excluded:
            severity = "info"
        self.issues.append(Issue(severity, code, message, self.document_number, self.group))

    def db_fields(self) -> dict[str, Any]:
        """Columns of legal_documents (and the ingest request) filled from the manifest."""
        return {
            "document_number": self.document_number,
            "title": self.title,
            "document_type": self.document_type,
            "issuer": self.issuer,
            "issued_date": _iso(self.issued_date),
            "effective_from": _iso(self.effective_from),
            "effective_to": _iso(self.effective_to),
            "source_type": "legal",
            "tax_types": self.tax_types,
        }


@dataclass
class Catalog:
    as_of: date
    entries: list[CatalogEntry]
    relations: list[Relation]
    issues: list[Issue]

    def to_dict(self) -> dict[str, Any]:
        entries = []
        for e in self.entries:
            item = asdict(e)
            item.pop("issues")
            for name in ("issued_date", "effective_from", "effective_to"):
                item[name] = _iso(getattr(e, name))
            item["db"] = e.db_fields()
            entries.append(item)
        return {
            "as_of": self.as_of.isoformat(),
            "summary": self.summary(),
            "entries": entries,
            "relations": [asdict(r) for r in self.relations],
            "issues": [asdict(i) for i in self.issues],
        }

    def summary(self) -> dict[str, Any]:
        by_validity: dict[str, int] = {}
        for e in self.entries:
            if e.ingest:
                by_validity[e.validity] = by_validity.get(e.validity, 0) + 1
        skipped: dict[str, int] = {}
        for e in self.entries:
            if not e.ingest:
                skipped[e.skip_reason or "?"] = skipped.get(e.skip_reason or "?", 0) + 1
        return {
            "entries": len(self.entries),
            "to_ingest": sum(e.ingest for e in self.entries),
            "ingest_by_validity": by_validity,
            "skipped": skipped,
            "relations": len(self.relations),
            "relations_resolved": sum(r.resolved for r in self.relations),
            "issues": {s: sum(i.severity == s for i in self.issues) for s in ("error", "warning", "info")},
        }


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


# ----------------------------------------------------------------------------- loading


def _load_manifests(corpus: Path) -> list[tuple[str, Path, list[dict[str, Any]]]]:
    """(group name, directory that `file` paths are relative to, documents) for every manifest."""
    found: list[tuple[str, Path, list[dict[str, Any]]]] = []
    root_manifest = corpus / "manifest.json"
    if root_manifest.exists():
        found.append(("van_ban", corpus, _documents(root_manifest)))
    for path in sorted(corpus.glob("*/manifest.json")):
        found.append((path.parent.name, path.parent, _documents(path)))
    return found


def _documents(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["documents"] if isinstance(data, dict) else data


def _parse_date(value: Any, issues: list[Issue], number: str, group: str, name: str) -> date | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        issues.append(Issue("error", "bad_date", f"{name}={value!r} không phải ngày ISO", number, group))
        return None


def _provenance(raw: dict[str, Any]) -> Literal["official", "reference", "unknown"]:
    source = raw.get("source_type")
    if source in OFFICIAL_PROVENANCE:
        return "official"
    if source == "tham_khao":
        return "reference"
    urls = [raw.get("source_url") or "", *(raw.get("verified_from") or [])]
    if any(domain in url for url in urls for domain in OFFICIAL_DOMAINS):
        return "official"
    return "unknown"


def _tax_types_and_topics(raw: dict[str, Any], group: str) -> tuple[list[str], list[str]]:
    profile = FOLDER_PROFILES.get(group, {"tax_types": [], "topics": []})
    topics = list(profile["topics"])
    area = raw.get("tax_area")
    types = [*profile["tax_types"]]
    if area:
        topics.append(area)
        types += TAX_AREA_MAP.get(area, [])
    types += tax_codes.guess_codes(" ".join(filter(None, [raw.get("title"), raw.get("topic")])))
    return tax_codes.normalize(types) or ["OTHER"], topics


def _entry(raw: dict[str, Any], group: str, base_dir: Path, corpus: Path) -> CatalogEntry:
    number = _nfc(str(raw.get("document_number") or "")).strip()
    parse_issues: list[Issue] = []
    issued = _parse_date(raw.get("issued_date"), parse_issues, number, group, "issued_date")
    start = _parse_date(raw.get("effective_from"), parse_issues, number, group, "effective_from")
    end = _parse_date(raw.get("effective_to"), parse_issues, number, group, "effective_to")
    end_shifted = end is not None and end.day != 1
    if end_shifted:
        # Manifests write "đến hết 30/6" as 2026-06-30 (last day in force) and "hết hiệu lực từ 01/7" as
        # 2026-07-01; legal_documents.effective_to is exclusive (retrieval keeps effective_to > on_date).
        end = end + timedelta(days=1)
    document_type = raw.get("document_type") or ""
    derived = False
    if start is None and document_type == "cong_van" and issued:
        start, derived = issued, True

    raw_status = raw.get("status_today")
    tax_types, topics = _tax_types_and_topics(raw, group)
    file_path = (base_dir / raw.get("file", "")).resolve()
    try:
        relative = file_path.relative_to(corpus.resolve()).as_posix()
    except ValueError:
        relative = str(raw.get("file"))
    entry = CatalogEntry(
        key=number_key(number) if number else "",
        document_number=re.sub(r"\s*\(.*?\)\s*$", "", number),
        title=_nfc(raw.get("title") or ""),
        document_type=document_type,
        issuer=raw.get("issuer"),
        issued_date=issued,
        effective_from=start,
        effective_to=end,
        effective_from_derived=derived,
        validity=STATUS_MAP.get(raw_status or "", "unknown"),
        raw_status=raw_status,
        tax_types=tax_types,
        topics=topics,
        provenance=_provenance(raw),
        group=group,
        file=relative,
        file_format=file_path.suffix.lstrip(".").lower(),
        legal_bases=[number_key(n) for n in raw.get("legal_bases") or []],
        excluded=raw.get("preferred") is False,
        snapshot=raw,
    )
    if entry.excluded:
        entry.block("not_preferred")
    for issue in parse_issues:
        entry.problem(issue.severity, issue.code, issue.message)

    if not number:
        entry.problem("error", "missing_number", "Thiếu document_number")
    if not entry.title:
        entry.problem("error", "missing_title", "Thiếu title")
    if document_type not in DOCUMENT_TYPES:
        entry.problem("error", "unknown_document_type", f"document_type={document_type!r} không nằm trong danh sách")
    if not file_path.is_file():
        entry.problem("error", "file_missing", f"Không thấy file {relative}")
    elif (raw.get("file_check") or {}).get("text_extractable") is False:
        entry.problem("error", "no_text_layer", f"{relative} không có lớp chữ (bản quét), không nạp được")
    if entry.provenance == "unknown":
        entry.problem(
            "warning", "unknown_provenance", f"source_type={raw.get('source_type')!r}, không rõ nguồn chính thức"
        )
    if derived:
        entry.problem("info", "start_date_from_issue_date", "Công văn: lấy ngày ban hành làm ngày bắt đầu áp dụng")
    if end_shifted:
        entry.problem(
            "info",
            "end_date_made_exclusive",
            f"effective_to {raw.get('effective_to')} là ngày cuối còn hiệu lực; lưu {end} (ngày bắt đầu hết hiệu lực)",
        )
    if raw_status == "con_hieu_luc_chua_cap_nhat":
        entry.problem("warning", "outdated_consolidation", "Bản hợp nhất chưa cập nhật các sửa đổi mới nhất")
    if entry.validity == "unknown":
        entry.problem("error", "unknown_status", f"status_today={raw_status!r} không xác định được hiệu lực")
    if entry.issued_date is None:
        entry.problem("warning", "missing_issue_date", "Thiếu issued_date")
    return entry


def _check_dates(entry: CatalogEntry, as_of: date) -> None:
    start, end = entry.effective_from, entry.effective_to
    derived = " (suy ra)" if entry.effective_to_derived else ""
    if start and end and end <= start:
        entry.problem("error", "invalid_date_range", f"effective_to {end}{derived} không sau effective_from {start}")
    if entry.validity == "expired" and end is None:
        entry.problem(
            "error",
            "expired_without_end_date",
            "Đã hết hiệu lực nhưng thiếu effective_to: khi truy xuất sẽ bị coi là đang có hiệu lực",
        )
    if entry.validity == "partially_expired":
        if end and end <= as_of:
            entry.problem(
                "warning",
                "status_contradicts_dates",
                f"Ghi hết hiệu lực một phần nhưng effective_to {end}{derived} đã qua: thực tế đã hết hiệu lực toàn bộ",
            )
        else:
            entry.problem(
                "warning", "partially_expired", "Hết hiệu lực một phần: phần đã bãi bỏ vẫn được truy xuất như hiện hành"
            )
    if start is None and entry.document_type != "van_ban_hop_nhat" and entry.validity != "unknown":
        entry.problem("warning", "missing_start_date", "Thiếu effective_from")
    if entry.issued_date and entry.issued_date > as_of:
        entry.problem("error", "issued_in_future", f"issued_date {entry.issued_date} sau ngày {as_of}")
    if entry.validity == "in_force" and end and end <= as_of:
        # A manifest date is a contradiction to fix; a derived one already makes retrieval correct.
        severity: Severity = "warning" if entry.effective_to_derived else "error"
        entry.problem(
            severity, "status_contradicts_dates", f"Ghi còn hiệu lực nhưng effective_to {end}{derived} đã qua"
        )
    if entry.validity == "in_force" and start and start > as_of:
        entry.problem("warning", "status_contradicts_dates", f"Ghi còn hiệu lực nhưng effective_from {start} chưa tới")
    if entry.validity == "not_yet_in_force" and start and start <= as_of:
        entry.problem(
            "warning", "status_contradicts_dates", f"Ghi chưa có hiệu lực nhưng effective_from {start} đã qua"
        )
    if entry.validity == "expired" and end and end > as_of:
        entry.problem("warning", "status_contradicts_dates", f"Ghi hết hiệu lực nhưng effective_to {end} chưa tới")


# ----------------------------------------------------------------------------- cross-entry checks


def _mark_duplicates(entries: list[CatalogEntry]) -> None:
    first: dict[str, CatalogEntry] = {}
    for entry in entries:
        if not entry.key:
            continue
        kept = first.get(entry.key)
        if kept is None:
            first[entry.key] = entry
            continue
        # Prefer an ingestable copy; otherwise keep the first one seen.
        if not kept.ingest and entry.ingest:
            kept, entry = entry, kept
            first[kept.key] = kept
        intentional = entry.excluded or kept.excluded
        entry.problem("info" if intentional else "warning", "duplicate", f"Trùng với {kept.file}; chỉ nạp một bản")
        entry.block("duplicate")


def _mentioned(text: str) -> set[str]:
    return {number_key(n) for n in _NUMBER_RE.findall(text)}


def _base_of_consolidation(vbhn: CatalogEntry) -> str | None:
    """The law a VBHN consolidates: the first number in its title ('... hợp nhất Luật 04/2007/QH12 và ...')."""
    numbers = _NUMBER_RE.findall(vbhn.title)
    return number_key(numbers[0]) if numbers else None


def _derive_end_dates(entries: list[CatalogEntry], relations: list[Relation]) -> None:
    """Fill a missing effective_to from the corpus itself, as ingestion does for `replaces`:
    a document ends when its replacement takes effect; a VBHN ends when the law it consolidates does."""
    by_key = {e.key: e for e in entries if e.key}
    replaced_from: dict[str, tuple[date, str]] = {}
    for r in relations:
        replacer = by_key.get(r.source_key)
        if r.relation_type != "replaces" or replacer is None or replacer.effective_from is None:
            continue
        current = replaced_from.get(r.target_key)
        if current is None or replacer.effective_from < current[0]:
            replaced_from[r.target_key] = (replacer.effective_from, replacer.document_number)

    for entry in entries:
        if entry.effective_to is not None or entry.validity == "reference":
            continue
        found = replaced_from.get(entry.key) or replaced_from.get(entry.key.split("@")[0])
        via = ""
        if found is None and entry.document_type == "van_ban_hop_nhat":
            base = _base_of_consolidation(entry)
            found = replaced_from.get(base) if base else None
            via = f" (văn bản được hợp nhất {base} bị thay thế)"
        if found is None:
            continue
        entry.effective_to, entry.effective_to_derived = found[0], True
        entry.problem(
            "info", "end_date_from_replacement", f"effective_to = {found[0]}, ngày {found[1]} có hiệu lực{via}"
        )


def _derive_letter_end_dates(entries: list[CatalogEntry], as_of: date) -> None:
    """An official letter interprets the documents it cites; it has no end date of its own. When every cited
    document found in the corpus has an end date, the letter ends with the last of them, so retrieval stops
    serving guidance written for repealed rules. Bases outside the corpus are unknown and ignored.
    `stale_bases` lists the bases already ended on `as_of` (for reports and ranking)."""
    by_key: dict[str, CatalogEntry] = {}
    for e in entries:
        if e.key:
            by_key.setdefault(e.key, e)
            by_key.setdefault(e.key.split("@")[0], e)
    for letter in entries:
        if letter.document_type != "cong_van":
            continue
        known = [by_key[k] for k in dict.fromkeys(letter.legal_bases) if k in by_key]
        if not known:
            continue
        letter.stale_bases = [b.document_number for b in known if b.effective_to and b.effective_to <= as_of]
        if any(b.effective_to is None for b in known) or letter.effective_to is not None:
            if letter.stale_bases:
                letter.problem(
                    "info", "partly_stale_bases", "Một phần căn cứ đã hết hiệu lực: " + ", ".join(letter.stale_bases)
                )
            continue
        end = max(b.effective_to for b in known if b.effective_to)
        if letter.effective_from and end <= letter.effective_from:
            # Issued after its bases ended: usually a transitional case (e.g. invoices issued before the change).
            letter.problem(
                "warning",
                "issued_after_bases_ended",
                f"Ban hành sau khi mọi căn cứ trong kho hết hiệu lực ({end}); có thể là trường hợp chuyển tiếp",
            )
            continue
        letter.effective_to, letter.effective_to_derived = end, True
        letter.problem(
            "info",
            "end_date_from_bases",
            f"effective_to = {end}: mọi căn cứ trong kho hết hiệu lực ("
            + ", ".join(f"{b.document_number} đến {b.effective_to}" for b in known)
            + ")",
        )


def _overlaps(a: CatalogEntry, b: CatalogEntry) -> bool:
    low, high = date.min, date.max
    return (a.effective_from or low) < (b.effective_to or high) and (b.effective_from or low) < (a.effective_to or high)


def _flag_consolidation_overlaps(entries: list[CatalogEntry]) -> None:
    """A VBHN repeats the original law and its amendments: when both are ingested and in force at the same
    time, retrieval returns the same provision twice."""
    by_key = {e.key: e for e in entries if e.ingest}
    for vbhn in entries:
        if vbhn.document_type != "van_ban_hop_nhat" or not vbhn.ingest:
            continue
        mentioned = _mentioned(vbhn.title) | _mentioned(vbhn.snapshot.get("notes") or "")
        for key in sorted(mentioned - {vbhn.key.split("@")[0]}):
            original = by_key.get(key)
            if original is None or original.document_type == "van_ban_hop_nhat" or not _overlaps(vbhn, original):
                continue
            reviewed = {number_key(n) for n in original.snapshot.get("overlap_reviewed") or []}
            if vbhn.key in reviewed or vbhn.key.split("@")[0] in reviewed:
                original.problem(
                    "info",
                    "overlaps_consolidated_text",
                    f"Trùng một phần với {vbhn.document_number}; đã xem và giữ cả hai (overlap_reviewed)",
                )
                continue
            original.problem(
                "warning",
                "overlaps_consolidated_text",
                f"Nội dung đã có trong {vbhn.document_number} ({vbhn.file}); cân nhắc chỉ nạp bản hợp nhất",
            )


def _relations(entries: list[CatalogEntry]) -> list[Relation]:
    known = {e.key for e in entries if e.key}
    bases: dict[str, list[str]] = {}
    for key in known:
        bases.setdefault(key.split("@")[0], []).append(key)

    def resolve(raw: str) -> str:
        key = number_key(extract_number(raw) or raw)
        if key in known:
            return key
        candidates = bases.get(key.split("@")[0], [])
        return candidates[0] if len(candidates) == 1 else key

    out: list[Relation] = []
    seen: set[tuple[str, str, str]] = set()

    def add(
        source: str,
        kind: Literal["replaces", "amends"],
        target: str,
        declared_in: str,
        affected_paths: list[str] | None = None,
    ) -> None:
        if (source, kind, target) in seen or source == target:
            return
        seen.add((source, kind, target))
        out.append(
            Relation(
                source,
                kind,
                target,
                source in known and target in known,
                declared_in,
                sorted(set(affected_paths or [])),
            )
        )

    def declared(raw: Any, entry: CatalogEntry) -> tuple[str, list[str]] | None:
        if isinstance(raw, str):
            return raw, []
        if not isinstance(raw, dict):
            entry.problem("error", "invalid_relation", "Quan hệ pháp lý phải là số hiệu hoặc object có target")
            return None
        target = raw.get("target") or raw.get("document_number")
        affected = raw.get("affected_paths", [])
        if not isinstance(target, str) or not target.strip():
            entry.problem("error", "invalid_relation", "Quan hệ pháp lý thiếu target/document_number")
            return None
        if not isinstance(affected, list) or not all(isinstance(path, str) and path.strip() for path in affected):
            entry.problem("error", "invalid_relation", f"affected_paths không hợp lệ cho quan hệ tới {target}")
            return None
        return target, [path.strip() for path in affected]

    for e in entries:
        if not e.key:
            continue
        for raw in e.snapshot.get("replaces") or []:
            if spec := declared(raw, e):
                target, affected = spec
                add(e.key, "replaces", resolve(target), e.document_number, affected)
        for raw in e.snapshot.get("amends") or []:
            if spec := declared(raw, e):
                target, affected = spec
                add(e.key, "amends", resolve(target), e.document_number, affected)
        for raw in e.snapshot.get("replaced_by") or []:
            if spec := declared(raw, e):
                target, affected = spec
                add(resolve(target), "replaces", e.key, e.document_number, affected)
    return out


# ----------------------------------------------------------------------------- entry point


def build_catalog(corpus: Path, as_of: date | None = None) -> Catalog:
    as_of = as_of or date.today()
    entries = [
        _entry(raw, group, base_dir, corpus)
        for group, base_dir, documents in _load_manifests(corpus)
        for raw in documents
    ]
    _mark_duplicates(entries)
    relations = _relations(entries)
    _derive_end_dates(entries, relations)
    _derive_letter_end_dates(entries, as_of)
    for entry in entries:
        _check_dates(entry, as_of)
    _flag_consolidation_overlaps(entries)
    issues = [issue for entry in entries for issue in entry.issues]
    return Catalog(as_of=as_of, entries=entries, relations=relations, issues=issues)
