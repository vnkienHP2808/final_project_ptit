"""Legacy ingestion constructor; canonical pipeline depends on persistence/event ports."""

from functools import partial

from app.config import get_settings
from app.infrastructure.messaging.legal_events import RedisLegalEventPublisher
from app.infrastructure.persistence.ingestion_uow import SqlAlchemyIngestionUnitOfWork
from app.modules.ingestion.pipeline import (
    IngestionPipeline as ApplicationIngestionPipeline,
)
from app.modules.ingestion.pipeline import (
    PreparedDocument as PreparedDocument,
)
from app.modules.ingestion.pipeline import (
    TagResult as TagResult,
)
from app.modules.ingestion.pipeline import (
    guess_tax_types as guess_tax_types,
)
from app.modules.ingestion.pipeline import (
    prepare_chunks as prepare_chunks,
)
from app.modules.ingestion.pipeline import (
    tag_tax_types as tag_tax_types,
)


class IngestionPipeline(ApplicationIngestionPipeline):
    def __init__(self, session_factory, embedder, gateway, downloader, redis=None, settings=None) -> None:
        self.session_factory = session_factory
        self.redis = redis
        settings = settings or get_settings()
        publisher = RedisLegalEventPublisher(redis, settings.events_stream) if redis is not None else None
        super().__init__(
            partial(SqlAlchemyIngestionUnitOfWork, session_factory), embedder, gateway, downloader, publisher, settings
        )
