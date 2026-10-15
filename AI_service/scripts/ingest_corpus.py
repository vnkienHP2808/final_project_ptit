"""Load the legal corpus into the `ai` database from catalog.json (incremental, safe to re-run).

    uv run python scripts/ingest_corpus.py --corpus "C:/Đồ_án/Tailieu/du_lieu_phap_luat" --dry-run
    uv run python scripts/ingest_corpus.py --corpus "C:/Đồ_án/Tailieu/du_lieu_phap_luat" [--only KEY ...] [--force]

Before: scripts/build_catalog.py, then scripts/audit_corpus.py with 0 blocking issues (checked here). Files are
uploaded to MinIO under content-addressed keys (`--local-files` skips MinIO and reads from the corpus folder).
Needs PostgreSQL (DATABASE_URL); Redis is optional (embedding cache). Writes `ingest_report.json`.
"""

import argparse
import asyncio
import io
import json
import logging
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from app.db import get_session_factory  # noqa: E402
from app.services.embedding import EmbeddingService  # noqa: E402
from app.services.ingestion.corpus import (  # noqa: E402
    CorpusError,
    ItemResult,
    apply_plan,
    build_plan,
    check_audit,
    load_json,
)
from app.services.ingestion.pipeline import IngestionPipeline  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_corpus import BLOCKING  # noqa: E402


def _print_plan(plan, verbose: bool) -> None:
    print("Kế hoạch:", json.dumps(plan.count(), ensure_ascii=False))
    for item in plan.items:
        if item.action == "unchanged" and not verbose:
            continue
        detail = "; ".join(item.reasons) or ", ".join(f"{k}: {a} -> {b}" for k, (a, b) in item.changes.items())
        print(f"  {item.action:9} {item.key:24} {detail[:160]}")


async def _redis_or_none(settings):
    try:
        from redis.asyncio import Redis

        redis = Redis.from_url(settings.redis_url)
        await redis.ping()
        return redis
    except Exception as exc:  # noqa: BLE001 - the cache is optional
        print(f"Redis không kết nối được ({exc.__class__.__name__}): chạy không có cache embedding")
        return None


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true", help="chỉ in kế hoạch, không ghi gì")
    parser.add_argument("--only", action="append", default=[], help="khóa catalog (lặp lại được), ví dụ 48/2024/QH15")
    parser.add_argument("--limit", type=int, default=None, help="chỉ nạp N văn bản đầu (thêm mới/nạp lại)")
    parser.add_argument("--force", action="store_true", help="nạp lại cả văn bản không đổi (sau khi sửa parser)")
    parser.add_argument("--local-files", action="store_true", help="đọc file từ thư mục kho, không dùng MinIO")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)

    catalog = load_json(args.corpus / "catalog.json")
    if catalog is None:
        print("Không thấy catalog.json: chạy scripts/build_catalog.py trước")
        return 2
    try:
        check_audit(catalog, load_json(args.corpus / "audit.json"), BLOCKING)
    except CorpusError as exc:
        print(f"Dừng: {exc}")
        return 2

    settings = get_settings()
    session_factory = get_session_factory()
    redis = None if args.dry_run else await _redis_or_none(settings)
    embedder = EmbeddingService(settings, redis=redis)
    only = {k for k in args.only} or None
    async with session_factory() as session:
        plan = await build_plan(session, catalog, args.corpus, embedder.model_name, only=only, force=args.force)
    if args.limit is not None:
        work = [i for i in plan.items if i.action in ("add", "reindex")][: args.limit]
        plan.items = [i for i in plan.items if i.action not in ("add", "reindex") or i in work]
    _print_plan(plan, args.verbose)
    if args.dry_run:
        return 0

    sources: dict[str, Path] = {i.object_key: i.source for i in plan.items if i.object_key}

    if args.local_files:

        async def upload(source: Path, key: str) -> None:
            return None

        async def download(key: str, dest: Path) -> Path:
            target = dest / Path(key).name
            shutil.copy(sources[key], target)
            return target
    else:
        from app.storage import download_object, ensure_bucket, get_minio

        await ensure_bucket()
        client = get_minio()

        async def upload(source: Path, key: str) -> None:
            def put() -> None:
                try:
                    client.stat_object(settings.minio_bucket, key)
                    return  # content-addressed: already there
                except Exception:  # noqa: BLE001 - minio raises S3Error for a missing object
                    pass
                data = source.read_bytes()
                client.put_object(settings.minio_bucket, key, io.BytesIO(data), len(data))

            await asyncio.to_thread(put)

        download = download_object

    pipeline = IngestionPipeline(session_factory, embedder, None, download, redis, settings)
    total = sum(i.action in ("add", "reindex") for i in plan.items)
    started = time.monotonic()
    counter = {"n": 0}

    def progress(result: ItemResult) -> None:
        if result.action in ("add", "reindex"):
            counter["n"] += 1
        mark = "OK " if result.ok else "LỖI"
        elapsed = time.monotonic() - started
        step = f"[{counter['n']}/{total}]"
        print(f"  {step} {mark} {result.action:9} {result.key:24} {result.detail[:100]} ({elapsed:.0f}s)")

    results = await apply_plan(plan, session_factory, pipeline, upload, progress)
    failed = [r for r in results if not r.ok]
    report = {
        "plan": plan.count(),
        "embedding_model": embedder.model_name,
        "seconds": round(time.monotonic() - started),
        "results": [r.__dict__ for r in results],
    }
    (args.corpus / "ingest_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Xong: {len(results) - len(failed)} thành công, {len(failed)} lỗi, {report['seconds']}s")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
