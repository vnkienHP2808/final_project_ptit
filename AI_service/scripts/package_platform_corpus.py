"""Package audited source documents, never database dumps or conversation history."""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.ingestion.corpus import check_audit  # noqa: E402
from scripts.audit_corpus import BLOCKING  # noqa: E402


def package(corpus: Path, output: Path, supplements: list[Path] | None = None) -> dict:
    entries_by_key, audited_by_key, files, relations = {}, {}, {}, {}
    dates = []
    for index, directory in enumerate([corpus, *(supplements or [])]):
        directory = directory.resolve()
        source_catalog = json.loads((directory / "catalog.json").read_text(encoding="utf-8"))
        audit = json.loads((directory / "audit.json").read_text(encoding="utf-8"))
        check_audit(source_catalog, audit, BLOCKING)
        dates.append(source_catalog["as_of"])
        audited_by_key.update({row["key"]: row for row in audit})
        for relation in source_catalog.get("relations", []):
            relations[json.dumps(relation, sort_keys=True)] = relation
        for entry in source_catalog["entries"]:
            if not entry["ingest"]:
                continue
            name = entry["file"].replace("\\", "/")
            source = (directory / name).resolve()
            if not source.is_relative_to(directory) or not source.is_file():
                raise ValueError(f"Missing or unsafe corpus source: {name}")
            target_name = name if not index else f"supplement-{index}/{name}"
            files[target_name] = source
            entries_by_key[entry["key"]] = {**entry, "file": target_name}
    catalog = {
        "as_of": max(dates),
        "entries": list(entries_by_key.values()),
        "relations": list(relations.values()),
        "issues": [],
    }
    catalog["summary"] = {"entries": len(entries_by_key), "to_ingest": len(entries_by_key)}
    audit = [audited_by_key[key] for key in entries_by_key]
    check_audit(catalog, audit, BLOCKING)
    payloads = {name: source.read_bytes() for name, source in files.items()}
    payloads["catalog.json"] = json.dumps(catalog, ensure_ascii=False, indent=2).encode("utf-8")
    payloads["audit.json"] = json.dumps(audit, ensure_ascii=False, indent=2).encode("utf-8")
    output.mkdir(parents=True, exist_ok=True)
    archive = output / "seed.zip"
    temporary = output / "seed.zip.tmp"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for name, content in sorted(payloads.items()):
            # Fixed timestamps make identical source packages reproducible.
            info = zipfile.ZipInfo(name.replace("\\", "/"), date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, content)
    temporary.replace(archive)
    manifest = {
        "format": 1,
        "catalog_as_of": catalog["as_of"],
        "documents": len(entries_by_key),
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "files": {name: hashlib.sha256(content).hexdigest() for name, content in sorted(payloads.items())},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--supplement", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, default=Path(__file__).parents[1] / "deploy/corpus")
    args = parser.parse_args()
    result = package(args.corpus, args.output, args.supplement)
    print(f"Packaged {result['documents']} documents; SHA-256 {result['archive_sha256']}")
