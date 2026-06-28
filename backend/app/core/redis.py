"""
Redis connection pool for spatial indexing and caching.
"""

# pyrefly: ignore [missing-import]
import redis.asyncio as redis

from app.core.config import settings

redis_pool: redis.Redis | None = None


async def init_redis() -> redis.Redis:
    """Create and return the global Redis connection pool."""
    global redis_pool
    redis_pool = redis.from_url(
        settings.redis_url,
        decode_responses=True,
    )
    # Verify connectivity
    await redis_pool.ping()
    return redis_pool


async def close_redis() -> None:
    """Close the Redis connection pool."""
    global redis_pool
    if redis_pool is not None:
        await redis_pool.close()
        redis_pool = None


def get_redis() -> redis.Redis:
    """FastAPI dependency that returns the Redis client."""
    if redis_pool is None:
        raise RuntimeError("Redis is not initialized. Call init_redis() first.")
    return redis_pool
