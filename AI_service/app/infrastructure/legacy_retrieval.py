"""Legacy retrieval constructor and query-helper exports."""

from app.infrastructure.persistence.chunk_repository import (
    PgVectorChunkRepository,
)
from app.infrastructure.persistence.chunk_repository import (
    build_filters as build_filters,
)
from app.infrastructure.persistence.chunk_repository import (
    build_tsquery as build_tsquery,
)
from app.modules.tax_qa.application.ports import Embedder as Embedder
from app.modules.tax_qa.application.ports import Reranker as Reranker
from app.modules.tax_qa.domain.retrieval import RetrievedChunk as RetrievedChunk
from app.modules.tax_qa.domain.retrieval import fuse_rankings as fuse_rankings
from app.modules.tax_qa.retrieval import RetrievalService as ApplicationRetrievalService


class RetrievalService(ApplicationRetrievalService):
    def __init__(self, session_factory, embedder, reranker=None, settings=None) -> None:
        self.session_factory = session_factory
        repository = PgVectorChunkRepository(session_factory) if session_factory is not None else None
        super().__init__(repository, embedder, reranker, settings)
