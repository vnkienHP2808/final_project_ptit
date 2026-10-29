"""Adapter for enqueue-only use cases."""

from app.infrastructure.messaging.jobs import create_job


class RedisJobQueue:
    def __init__(self, session, redis) -> None:
        self.session = session
        self.redis = redis

    async def enqueue(self, job_type: str, scope: dict, created_by: int | None = None) -> str:
        return (await create_job(self.session, self.redis, job_type, scope, created_by=created_by)).id
