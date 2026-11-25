"""Best-effort legal_document.updated publication after ingestion commits."""

import json
import logging

log = logging.getLogger(__name__)


class RedisLegalEventPublisher:
    def __init__(self, redis, stream: str) -> None:
        self.redis = redis
        self.stream = stream

    async def publish(self, summary: dict) -> None:
        try:
            await self.redis.xadd(
                self.stream,
                {
                    "type": "legal_document.updated",
                    "document_id": summary["document_id"],
                    "superseded": json.dumps(summary["superseded"]),
                    "tax_types": json.dumps(summary["tax_types"]),
                },
            )
        except Exception:
            log.exception("failed to publish legal_document.updated for %s", summary["document_id"])
