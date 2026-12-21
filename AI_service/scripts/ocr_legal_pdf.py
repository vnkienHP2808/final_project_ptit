"""Transcribe a scanned legal PDF with the vision model, as staging would, and write what the reviewer would get.

usage: python scripts/ocr_legal_pdf.py SCAN.pdf OUTPUT_DIR
Writes OUTPUT_DIR/pages/NN.jpg (the images sent), transcript.txt and summary.json (cost, time, the articles the
structure parser found, the header fields read from the transcript). Nothing is stored in the database. Model calls
are billed (route "transcribe_legal_page").
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bootstrap import get_gateway  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.modules.ingestion.domain.header import from_filename, from_text  # noqa: E402
from app.modules.ingestion.ocr import scanned_images, transcribe_pages  # noqa: E402
from app.modules.ingestion.pipeline import ingest_report, prepare_chunks  # noqa: E402
from app.shared.tracing import TraceContext  # noqa: E402


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf")
    parser.add_argument("output")
    args = parser.parse_args()
    settings = get_settings()
    source, out = Path(args.pdf), Path(args.output)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    images = scanned_images(source.read_bytes(), settings.legal_ocr_max_pages)
    for index, image in enumerate(images, 1):
        (out / "pages" / f"{index:02d}.jpg").write_bytes(image)
    trace = TraceContext(flow="legal_ocr")
    started = time.perf_counter()
    text = await transcribe_pages(get_gateway(), images, settings.legal_ocr_concurrency, trace)
    seconds = round(time.perf_counter() - started, 1)
    (out / "transcript.txt").write_text(text, encoding="utf-8")
    prepared = prepare_chunks(text, settings.chunk_min_tokens, settings.chunk_max_tokens)
    calls = [e for e in trace.events if e.model_name]
    named = from_filename(source.name)
    summary = {
        "file": source.name, "pages": len(images), "seconds": seconds, "model_calls": len(calls),
        "models": sorted({e.model_name for e in calls}),
        "cost_usd": round(sum(e.estimated_cost for e in calls), 6),
        "page_seconds": [round(e.duration_ms / 1000, 1) for e in calls],
        "characters": len(text), "unclear_marks": text.count("[không rõ]"),
        "header": {k: str(v) for k, v in {**named, **from_text(text, named.get("document_number"))}.items()},
        "report": ingest_report(prepared, [], len(images)),
        "articles": prepared.headings,
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("pages", "seconds", "model_calls", "models", "cost_usd", "characters",
                                              "unclear_marks")}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
