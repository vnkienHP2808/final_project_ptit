from functools import lru_cache

from redis.asyncio import Redis

from app.config import get_settings


@lru_cache
def get_redis() -> Redis:
    """The shared client (answer path, job queue, events): a slow or hung Redis fails fast instead of holding the
    request; callers that treat Redis as optional (the embedding cache) then go on without it."""
    settings = get_settings()
    return Redis.from_url(settings.redis_url, decode_responses=True,
                          socket_connect_timeout=settings.redis_connect_timeout_s,
                          socket_timeout=settings.redis_command_timeout_s)


def blocking_redis(block_ms: int) -> Redis:
    """A client for blocking reads (the job worker's XREADGROUP): its command timeout leaves room for `block_ms`, so an
    idle stream is not mistaken for a hung server."""
    settings = get_settings()
    return Redis.from_url(settings.redis_url, decode_responses=True,
                          socket_connect_timeout=settings.redis_connect_timeout_s,
                          socket_timeout=block_ms / 1000 + settings.redis_command_timeout_s)


def redis_dependency() -> Redis:
    """FastAPI dependency (overridable in tests) for routes that enqueue jobs."""
    return get_redis()
