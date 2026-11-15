# One-shot importer for the curated ERP product photos (Compose service erp-images).
# Only the dependencies are baked in; the script and photos are mounted read-only.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir minio==7.2.20 psycopg2-binary==2.9.12
WORKDIR /db
CMD ["python", "import_product_images.py"]
