from functools import lru_cache

from redis.asyncio import Redis

from app.config import get_settings


@lru_cache
def get_redis() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def redis_dependency() -> Redis:
    """FastAPI dependency (overridable in tests) for routes that enqueue jobs."""
    return get_redis()
