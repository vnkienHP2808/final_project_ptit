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

    async def get(self, key: str, max_bytes: int) -> bytes | None:
        """The stored file, None when the key is gone; larger than max_bytes raises (read whole into memory)."""
        from minio.error import S3Error

        from app.shared.errors import InvalidInput

        client, bucket = get_minio(), get_settings().minio_bucket
        try:
            stat = await asyncio.to_thread(client.stat_object, bucket, key)
        except S3Error as exc:
            if exc.code in ("NoSuchKey", "NoSuchBucket"):
                return None
            raise
        if stat.size is not None and stat.size > max_bytes:
            raise InvalidInput(f"The file is larger than {max_bytes} bytes", code="file_too_large")

        def read() -> bytes:
            response = client.get_object(bucket, key)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()

        return await asyncio.to_thread(read)

    async def delete(self, key: str) -> None:
        # S3 semantics: deleting a key that is already gone succeeds.
        await asyncio.to_thread(get_minio().remove_object, get_settings().minio_bucket, key)
