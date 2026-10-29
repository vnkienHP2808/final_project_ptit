import asyncio
from functools import lru_cache
from pathlib import Path, PurePosixPath

from minio import Minio

from app.config import get_settings


@lru_cache
def get_minio() -> Minio:
    settings = get_settings()
    return Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=settings.minio_secure,
    )


async def download_object(key: str, dest_dir: Path, bucket: str | None = None) -> Path:
    """Download one object from MinIO into dest_dir, keeping its file name (and therefore its suffix)."""
    target = dest_dir / PurePosixPath(key).name
    client = get_minio()
    await asyncio.to_thread(client.fget_object, bucket or get_settings().minio_bucket, key, str(target))
    return target


async def ensure_bucket(bucket: str | None = None) -> None:
    name = bucket or get_settings().minio_bucket
    client = get_minio()
    if not await asyncio.to_thread(client.bucket_exists, name):
        await asyncio.to_thread(client.make_bucket, name)


class MinioObjectStorage:
    """Upload adapter used by the document application service."""

    async def put(self, key: str, content: bytes) -> None:
        import asyncio
        import io

        await ensure_bucket()
        await asyncio.to_thread(
            get_minio().put_object, get_settings().minio_bucket, key, io.BytesIO(content), len(content)
        )

    async def delete(self, key: str) -> None:
        # S3 semantics: deleting a key that is already gone succeeds.
        await asyncio.to_thread(get_minio().remove_object, get_settings().minio_bucket, key)
