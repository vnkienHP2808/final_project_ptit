"""Build the normalized corpus catalog and a review report from the manifests.

    uv run python scripts/build_catalog.py --corpus "C:/Đồ_án/Tailieu/du_lieu_phap_luat"

Writes `catalog.json` (input for corpus ingestion) and `BAO_CAO_CHUAN_HOA.md` (issues to review) into the
corpus folder. Manifests are not modified. Exit code 1 when there are errors.
"""

import argparse
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ingestion.catalog import Catalog, build_catalog  # noqa: E402

SEVERITY_TITLES = {"error": "Lỗi (chặn nạp)", "warning": "Cảnh báo (cần xem)", "info": "Thông tin"}
VALIDITY_LABELS = {
    "in_force": "Còn hiệu lực",
    "partially_expired": "Hết hiệu lực một phần",
    "expired": "Hết hiệu lực",
    "not_yet_in_force": "Chưa có hiệu lực",
    "reference": "Công văn tham khảo",
    "unknown": "Không xác định",
}


def render_report(catalog: Catalog) -> str:
    s = catalog.summary()
    lines = [
        "# Báo cáo chuẩn hóa manifest kho văn bản",
        "",
        f"Sinh tự động bởi `AI_service/scripts/build_catalog.py`, tính hiệu lực theo ngày {catalog.as_of}. "
        "Không sửa tay file này; sửa manifest gốc rồi chạy lại script.",
        "",
        "## Tổng quan",
        "",
        f"- Mục trong các manifest: {s['entries']}",
        f"- Sẽ nạp: **{s['to_ingest']}**",
    ]
    for validity, count in sorted(s["ingest_by_validity"].items(), key=lambda kv: -kv[1]):
        lines.append(f"  - {VALIDITY_LABELS[validity]}: {count}")
    lines.append(f"- Không nạp: {s['entries'] - s['to_ingest']}")
    for reason, count in sorted(s["skipped"].items(), key=lambda kv: -kv[1]):
        lines.append(f"  - `{reason}`: {count}")
    lines += [
        f"- Quan hệ văn bản: {s['relations']} (cả hai đầu đều có trong kho: {s['relations_resolved']})",
        f"- Vấn đề: {s['issues']['error']} lỗi, {s['issues']['warning']} cảnh báo, {s['issues']['info']} thông tin",
        "",
        "## Số văn bản sẽ nạp theo nhóm",
        "",
        "| Nhóm | Nạp | Không nạp |",
        "|---|---|---|",
    ]
    groups: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for e in catalog.entries:
        groups[e.group][0 if e.ingest else 1] += 1
    for group, (ok, skipped) in groups.items():
        lines.append(f"| `{group}` | {ok} | {skipped} |")

    for severity in ("error", "warning", "info"):
        items = [i for i in catalog.issues if i.severity == severity]
        if not items:
            continue
        lines += ["", f"## {SEVERITY_TITLES[severity]}: {len(items)}", ""]
        by_code: dict[str, list] = defaultdict(list)
        for issue in items:
            by_code[issue.code].append(issue)
        for code, group_items in sorted(by_code.items(), key=lambda kv: -len(kv[1])):
            lines += [f"### `{code}` ({len(group_items)})", ""]
            if code in {"start_date_from_issue_date", "partially_expired"} and len(group_items) > 8:
                lines.append(f"- {group_items[0].message}. Áp dụng cho {len(group_items)} văn bản:")
                lines.append("  " + ", ".join(f"{i.document_number}" for i in group_items))
            else:
                for issue in group_items:
                    lines.append(f"- `{issue.group}` **{issue.document_number}**: {issue.message}")
            lines.append("")

    unresolved = [r for r in catalog.relations if not r.resolved]
    lines += [
        "## Quan hệ trỏ ra ngoài kho",
        "",
        f"{len(unresolved)} quan hệ có một đầu không nằm trong kho. Không lưu được vào "
        "`legal_document_relations` (cần cả hai văn bản trong DB), chỉ giữ trong `metadata_snapshot`.",
        "",
    ]
    for r in unresolved:
        lines.append(f"- {r.source_key} `{r.relation_type}` {r.target_key} (khai trong {r.declared_in})")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=None, help="default: the corpus folder")
    parser.add_argument("--as-of", type=date.fromisoformat, default=None, help="default: today")
    args = parser.parse_args()

    catalog = build_catalog(args.corpus, as_of=args.as_of)
    out_dir = args.out_dir or args.corpus
    (out_dir / "catalog.json").write_text(
        json.dumps(catalog.to_dict(), ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (out_dir / "BAO_CAO_CHUAN_HOA.md").write_text(render_report(catalog), encoding="utf-8")
    s = catalog.summary()
    print(f"{s['entries']} entries, {s['to_ingest']} to ingest, issues: {s['issues']}")
    print(f"wrote {out_dir / 'catalog.json'} and {out_dir / 'BAO_CAO_CHUAN_HOA.md'}")
    return 1 if s["issues"]["error"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
