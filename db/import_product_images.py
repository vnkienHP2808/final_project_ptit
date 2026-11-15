"""Import the curated ERP product photos into MinIO and `attachments` (minio + psycopg2 only).

Runs in the one-shot `erp-images` Compose service after the full ERP seed, or from
the repository root: `python db/import_product_images.py`. Settings come from the
process environment first, then the root `.env`; secrets are never printed.
Re-running is safe: objects are keyed by content hash and rows use ON CONFLICT.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

DB_DIR = Path(__file__).resolve().parent
IMAGES = DB_DIR / 'product-images'
MANIFEST = IMAGES / 'manifest.json'
WAIT_SECONDS = int(os.environ.get('IMAGE_IMPORT_WAIT_SECONDS', '120'))


def settings() -> dict:
    result = {}
    env_file = DB_DIR.parent / '.env'
    if env_file.exists():
        for line in env_file.read_text(encoding='utf-8-sig').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                key, value = line.split('=', 1)
                result[key.strip()] = value.strip().strip('"').strip("'")
    result.update({k: v for k, v in os.environ.items() if v})
    return result


def retry(action, what: str):
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        try:
            return action()
        except Exception as error:  # noqa: BLE001 - service may still be starting
            if time.monotonic() > deadline:
                raise RuntimeError(f'{what} not reachable after {WAIT_SECONDS}s: {type(error).__name__}') from error
            time.sleep(3)


def storage(config: dict):
    from minio import Minio

    # Inside Compose MINIO_ENDPOINT is the internal address; on the host the public one is reachable.
    url = urlsplit(config.get('MINIO_ENDPOINT') or config.get('MINIO_PUBLIC_ENDPOINT', 'http://localhost:9000'))
    client = Minio(
        url.netloc,
        access_key=config.get('MINIO_ACCESS_KEY', 'minioadmin'),
        secret_key=config.get('MINIO_SECRET_KEY', 'minioadmin'),
        secure=url.scheme == 'https',
        region='us-east-1',
    )
    bucket = config.get('MINIO_BUCKET', 'smallbiz-attachments')
    if not retry(lambda: client.bucket_exists(bucket), 'MinIO'):
        client.make_bucket(bucket)
    return client, bucket


def database(config: dict):
    import psycopg2

    connection = retry(
        lambda: psycopg2.connect(
            config['DB_URL'].removeprefix('jdbc:'),
            user=config['DB_USERNAME'],
            password=config['DB_PASSWORD'],
            connect_timeout=10,
            application_name='smallbiz_product_images',
        ),
        'ERP database',
    )
    with connection.cursor() as cursor:
        cursor.execute('SELECT current_database()')
        if cursor.fetchone()[0] == 'ai':
            connection.close()
            raise RuntimeError('Refusing to write product images into the AI database')
    connection.rollback()
    return connection


def import_images() -> dict:
    config = settings()
    client, bucket = storage(config)
    rows = [row for row in json.loads(MANIFEST.read_text(encoding='utf-8')) if row.get('file')]
    connection = database(config)
    created = 0
    # Manifest rows can name products created by hand on the curator's database; skip those, report them.
    not_installed = []
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(20261115,2)')
            cursor.execute("SELECT id FROM users WHERE username='demo_admin'")
            uploader = cursor.fetchone()
            if not uploader:
                raise RuntimeError('demo_admin missing: load db/seed-full-erp.sql first')
            for row in rows:
                cursor.execute(
                    'SELECT p.id FROM products p JOIN product_variants v ON v.product_id=p.id WHERE v.sku=%s AND p.name=%s',
                    (row['sku'], row['name']),
                )
                found = cursor.fetchone()
                if not found:
                    not_installed.append(row['sku'])
                    continue
                product_id = found[0]
                key = f"product/{product_id}/catalog-{row['sha256'][:20]}." + row['file'].rsplit('.', 1)[1]
                path = IMAGES / row['file']
                content = path.read_bytes()
                if hashlib.sha256(content).hexdigest() != row['sha256']:
                    raise RuntimeError(f'Local image hash mismatch: {path.name}')
                client.put_object(
                    bucket, key, io.BytesIO(content), len(content), content_type=row['content_type'],
                    metadata={'source': 'public-product-catalog', 'sha256': row['sha256']},
                )
                if client.stat_object(bucket, key).size != len(content):
                    raise RuntimeError('Stored image size mismatch')
                # Replace only photos created by this importer; preserve manual uploads.
                cursor.execute(
                    "DELETE FROM attachments WHERE entity_type='PRODUCT' AND entity_id=%s AND file_key LIKE %s AND file_key<>%s",
                    (product_id, f'product/{product_id}/catalog-%', key),
                )
                cursor.execute(
                    """INSERT INTO attachments(entity_type,entity_id,file_key,file_name,file_type,file_size,is_primary,uploaded_by)
                    SELECT 'PRODUCT',%s,%s,%s,'IMAGE',%s,
                    NOT EXISTS(SELECT 1 FROM attachments WHERE entity_type='PRODUCT' AND entity_id=%s AND is_primary),%s
                    ON CONFLICT(file_key) DO NOTHING RETURNING id""",
                    (product_id, key, path.name, len(content), product_id, uploader[0]),
                )
                if cursor.fetchone():
                    created += 1
            if len(not_installed) == len(rows):
                raise RuntimeError('No manifest product is installed: load db/seed-full-erp.sql first')
            cursor.execute(
                "SELECT count(*) FROM products p WHERE NOT p.is_deleted AND NOT EXISTS(SELECT 1 FROM attachments a "
                "WHERE a.entity_type='PRODUCT' AND a.entity_id=p.id AND a.file_type='IMAGE' AND a.is_primary)"
            )
            missing = cursor.fetchone()[0]
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    result = {
        'uploaded': len(rows) - len(not_installed),
        'attachments_created': created,
        'not_installed': not_installed,
        'products_without_primary_image': missing,
    }
    print(json.dumps(result), flush=True)
    return result


if __name__ == '__main__':
    import_images()
