"""Pair the originals the corpus deliberately does not ingest (catalog: skip_reason "not_preferred") with the
consolidated copies it does ingest, by title (law_tools.title_key). read_article then reads a reference to the
original (e.g. "Điều 9 Nghị định số 320/2025/NĐ-CP") in its copy (19/VBHN-BTC), same article number.

    uv run --no-sync python scripts/build_consolidated_copies.py --corpus "C:/Đồ_án/Tailieu/du_lieu_phap_luat"

Writes app/data/consolidated_copies.v1.json. Run again after build_catalog.py changes the catalog.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.tax_qa.workflows.law_tools import title_key  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "app/data/consolidated_copies.v1.json"


def pairs(catalog: dict) -> dict:
    entries = catalog["entries"]
    copies = [e for e in entries if e.get("ingest") and e.get("document_type") == "van_ban_hop_nhat"]
    out = {}
    for original in entries:
        if original.get("skip_reason") != "not_preferred":
            continue
        name = title_key(original["title"])
        matched = sorted({c["document_number"] for c in copies if title_key(c["title"]) == name})
        if matched:
            out[original["document_number"]] = {"title": original["title"], "copies": matched}
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", required=True)
    args = parser.parse_args()
    catalog = json.loads((Path(args.corpus) / "catalog.json").read_text(encoding="utf-8"))
    data = {"catalog_as_of": catalog.get("as_of"), "copies": pairs(catalog)}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"originals": len(data["copies"]), "out": str(OUT.name)}))


if __name__ == "__main__":
    main()
