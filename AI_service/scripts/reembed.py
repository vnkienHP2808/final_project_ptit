"""Re-embed every retrieval chunk with the currently configured embedding model.

Run after changing EMBEDDING_PROVIDER / LOCAL_EMBEDDING_MODEL / MODEL_EMBEDDING:
    uv run python scripts/reembed.py [--batch-size 64]
Safe to interrupt and re-run: it only touches chunks whose embedding_model differs from the active one.
"""

import argparse
import asyncio
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.db import get_session_factory  # noqa: E402
from app.redis_client import get_redis  # noqa: E402
from app.services.embedding import EmbeddingService  # noqa: E402
from app.services.reembed import reembed_corpus  # noqa: E402


async def main(batch_size: int) -> int:
    settings = get_settings()
    embedder = EmbeddingService(settings, redis=get_redis())
    print(f"provider={settings.embedding_provider} model={embedder.model_name}")
    started = time.perf_counter()
    changed = await reembed_corpus(get_session_factory(), embedder, batch_size=batch_size)
    elapsed = time.perf_counter() - started
    rate = f", {elapsed / changed * 1000:.0f} ms/chunk" if changed else ""
    print(f"re-embedded {changed} chunks in {elapsed:.1f}s{rate}")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=64)
    sys.exit(asyncio.run(main(parser.parse_args().batch_size)))
