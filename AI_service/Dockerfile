FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /service
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Local models (bge-m3 embeddings, reranker). CPU-only torch keeps the image ~1 GB smaller than the CUDA build.
# Build with --build-arg INSTALL_LOCAL_MODELS=false to use EMBEDDING_PROVIDER=openrouter only.
ARG INSTALL_LOCAL_MODELS=true
RUN if [ "$INSTALL_LOCAL_MODELS" = "true" ]; then       pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu &&       pip install --no-cache-dir "sentence-transformers>=3.0,<6.0";     fi
# JEV (ENABLE_JEV=true): the `jev` extra of pyproject.toml, not in requirements.txt
RUN pip install --no-cache-dir "typesafe-sdk==0.7.5"
ENV HF_HOME=/models
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini .
COPY scripts ./scripts
EXPOSE 8000
# API:    docker run ... (default command)
# Worker: docker run ... python -m app.workers.consumer
# Schema: docker run ... alembic upgrade head
# Re-embed after changing the embedding model: docker run ... python scripts/reembed.py
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
