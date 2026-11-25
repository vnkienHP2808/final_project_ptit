"""Shared application contracts used by HTTP entrypoints."""

from typing import Protocol


class JobQueue(Protocol):
    async def enqueue(self, job_type: str, scope: dict, created_by: int | None = None) -> str: ...
