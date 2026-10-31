"""Re-embed the legal corpus after the embedding model changes (EMBEDDING_PROVIDER / model settings).

Only retrieval chunks (level "khoan") carry vectors. Chunks whose `embedding_model` differs from the active model are
re-embedded in batches, each batch committed on its own, so the job can be interrupted and resumed. Until a chunk is
re-embedded, retrieval ignores it (it filters on the active model), so answers are never built from mixed spaces.
"""

import logging
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.models import LegalChunk

log = logging.getLogger(__name__)


class Embedder(Protocol):
    model_name: str

    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


async def reembed_corpus(
    session_factory: async_sessionmaker[AsyncSession], embedder: Embedder, batch_size: int = 64
) -> int:
    target = embedder.model_name
    changed = 0
    while True:
        async with session_factory() as session:
            chunks = list(
                await session.scalars(
                    select(LegalChunk)
                    .where(
                        LegalChunk.level == "khoan",
                        or_(LegalChunk.embedding_model.is_(None), LegalChunk.embedding_model != target),
                    )
                    .order_by(LegalChunk.id)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
            )
            if not chunks:
                return changed
            vectors = await embedder.embed_batch([c.content for c in chunks])
            for chunk, vector in zip(chunks, vectors, strict=True):
                chunk.embedding = vector
                chunk.embedding_model = target
            await session.commit()
            changed += len(chunks)
            log.info("re-embedded %d chunks with %s", changed, target)
