"""Legacy constructor and HTTPException behavior for app.services.chat callers.

Production uses bootstrap.get_chat_service and the transport-independent application service.
"""

from functools import partial, wraps

from app.entrypoints.errors import CodedHTTPException, status_for
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.modules.tax_qa.application.service import ChatService as ApplicationChatService
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.shared.errors import ApplicationError


def _http_errors(method):
    @wraps(method)
    async def wrapped(*args, **kwargs):
        try:
            return await method(*args, **kwargs)
        except ApplicationError as exc:
            raise CodedHTTPException(status_for(exc), str(exc), exc.code) from exc

    return wrapped


class ChatService(ApplicationChatService):
    def __init__(self, session_factory, deps) -> None:
        self.session_factory = session_factory
        self.deps = deps

        async def workflow(request, trace):
            return await run_tax_qa(request, deps, trace)

        super().__init__(
            partial(SqlAlchemyChatUnitOfWork, session_factory),
            workflow,
            deps.settings.history_max_turns if deps else 0,
        )

    ask = _http_errors(ApplicationChatService.ask)
    history = _http_errors(ApplicationChatService.history)
    expert_review = _http_errors(ApplicationChatService.expert_review)
    feedback = _http_errors(ApplicationChatService.feedback)
    sessions = _http_errors(ApplicationChatService.sessions)
    review_queue = _http_errors(ApplicationChatService.review_queue)
