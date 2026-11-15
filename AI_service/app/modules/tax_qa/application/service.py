"""Chat use cases. Transactions are explicit; HTTP and ORM stay in adapters."""

import json
import logging
import time
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from app.modules.tax_qa.application.ports import ProductReader, QAWorkflow, UnitOfWorkFactory
from app.modules.tax_qa.domain.applicability import confirmed_company_context
from app.modules.tax_qa.domain.chat import check_legal_basis, check_owner
from app.modules.tax_qa.domain.clarification import asking
from app.modules.tax_qa.domain.conversation_memory import completed_memory
from app.modules.tax_qa.domain.product_resolution import (
    references,
    resolve_candidates,
    search_scope,
    should_search,
)
from app.modules.tax_qa.domain.products import product_snapshot
from app.shared.errors import Conflict, InvalidInput, NotFound, ServiceUnavailable
from app.shared.tracing import TraceContext

log = logging.getLogger(__name__)


class ChatService:
    def __init__(self, uow_factory: UnitOfWorkFactory, workflow: QAWorkflow, history_max_turns: int,
                 product_reader: ProductReader | None = None, session_lock_seconds: float = 70.0) -> None:
        self.uow_factory = uow_factory
        self.workflow = workflow
        self.history_max_turns = history_max_turns
        self.product_reader = product_reader
        self.session_lock_seconds = session_lock_seconds

    async def product_catalog(self) -> dict:
        if self.product_reader is None:
            raise ServiceUnavailable("Chưa cấu hình kết nối dữ liệu sản phẩm ERP.")
        return {"items": [product_snapshot(p) for p in await self.product_reader.products({"limit": 100})]}

    async def ask(
        self, session_id: str, question: str, company_context: dict, user_id: int | None, on_date: date | None = None,
        product_ids: list[int] | None = None, roles: tuple[str, ...] | list[str] = (),
    ) -> dict:
        request_started = time.perf_counter()
        trace = TraceContext(flow="tax_qa", session_id=session_id)
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_or_create_session(session_id, user_id, company_context, question)
            check_owner(chat, user_id)
            now = datetime.now(UTC)
            if not await uow.chat.acquire_session_lock(
                session_id, now + timedelta(seconds=self.session_lock_seconds), now
            ):
                raise Conflict("Phiên chat đang xử lý một câu hỏi khác; vui lòng chờ.", code="session_busy")
            history = await uow.chat.recent_history(session_id, self.history_max_turns)
            context = confirmed_company_context(
                {
                    "question": question,
                    "history": history,
                    "company_context": company_context or chat.company_context or {},
                }
            )
            if context != (chat.company_context or {}):
                # Reuse the repository's existing profile update in the same owned transaction.
                await uow.chat.get_or_create_session(session_id, user_id, context, question)
            await uow.commit()
        try:
            return await self._answer(session_id, question, on_date, product_ids, history, context, trace,
                                      request_started, roles)
        except BaseException:
            await self._release_lock(session_id)
            raise

    async def _release_lock(self, session_id: str) -> None:
        try:
            async with self.uow_factory() as uow:
                await uow.chat.release_session_lock(session_id)
                await uow.commit()
        except Exception:
            log.exception("could not release chat session lock %s; it expires on its own", session_id)

    async def _answer(
        self, session_id: str, question: str, on_date: date | None, product_ids: list[int] | None,
        history: list[dict], context: dict, trace: TraceContext, request_started: float,
        roles: tuple[str, ...] | list[str] = (),
    ) -> dict:
        trace.record("chat_history_load", request_started, output_excerpt="completed")
        products_started = time.perf_counter()
        selected_products = []
        product_hints: list[dict] = []
        resolution = None
        last_reply = next((m for m in reversed(history) if m.get("role") == "assistant"), {})
        last_state = last_reply.get("conversation_state") or {}
        pending_choices = (last_state.get("product_resolution") or {}).get("status") == "ambiguous"
        if not product_ids and self.product_reader is not None and should_search(question, pending=pending_choices):
            candidates = [product_snapshot(p) for p in await self.product_reader.products(search_scope(question))]
            if pending_choices:
                allowed = {c["id"] for c in last_state["product_resolution"].get("candidates", [])}
                # A full new tax question may change topic/product. Only a short
                # selection reply is confined to the previous candidate list.
                if not should_search(question):
                    candidates = [p for p in candidates if p["id"] in allowed]
            selected_products, resolution = resolve_candidates(question, candidates)
            if resolution and resolution["status"] == "ambiguous" and resolution["matched_by"] == "partial" \
                    and not pending_choices:
                # Word fragments decide nothing on their own ("toàn bộ" -> "toan", "bo" matched "Sach ke toan",
                # "Banh quy bo"). Only an exact SKU/name, several exact names, or a reply to a product picker may
                # stop the question here; otherwise the candidates travel as hints and the workflow's own analysis
                # decides whether a product is needed (then the picker is shown with these candidates).
                product_hints = resolution["candidates"]
                trace.record("erp_product_partial_deferred", time.perf_counter(), output_excerpt=json.dumps(
                    {"candidate_ids": [c["id"] for c in product_hints]}))
                resolution = None
        if product_ids:
            if len(product_ids) > 3 or any(type(n) is not int or n <= 0 for n in product_ids):
                raise InvalidInput("Chọn tối đa 3 ID sản phẩm hợp lệ.")
            if self.product_reader is None:
                raise ServiceUnavailable("Chưa cấu hình kết nối dữ liệu sản phẩm ERP.")
            rows = await self.product_reader.products({"product_ids": list(dict.fromkeys(product_ids))})
            by_id = {row["id"]: row for row in rows}
            if set(by_id) != set(product_ids):
                raise InvalidInput("Sản phẩm đã chọn không tồn tại hoặc đã ngừng sử dụng; vui lòng chọn lại.")
            selected_products = [product_snapshot(by_id[n]) for n in dict.fromkeys(product_ids)]
            resolution = {**(resolution or {"status": "matched", "matched_by": "selection", "candidates": []}),
                          "products": [references(p) for p in selected_products]}
        if selected_products:
            for product in selected_products:
                trace.record("erp_product_selection", time.perf_counter(), output_excerpt=json.dumps({
                    "product_id": product["id"], "name": product["name"], "updated_at": product.get("updated_at"),
                    "declared_tax_is_legal_evidence": False}, ensure_ascii=False))
        user_message_id = str(uuid4())
        trace.record("chat_product_lookup", products_started, output_excerpt="completed")
        memory = next((m["conversation_state"] for m in reversed(history) if m.get("conversation_state")), {})
        workflow_started = time.perf_counter()
        if resolution and resolution["status"] == "ambiguous":
            result = {"answer": "Em tìm thấy các sản phẩm có thể phù hợp. Anh/chị chọn đúng sản phẩm bên dưới "
                                "hoặc ghi rõ tên/SKU để em tiếp tục câu hỏi đang hỏi.",
                      **asking("product"), "citations": [], "confidence": 0,
                      "needs_expert": False, "status": "needs_clarification", "intent": "tax_question",
                      "trace_id": trace.trace_id, "caveats": []}
        else:
            result = await self.workflow(
                {
                    "session_id": session_id,
                    "question": question,
                    "company_context": context,
                    "history": history,
                    "on_date": on_date,
                    "current_turn_id": user_message_id,
                    "conversation_memory": memory,
                    "user_roles": list(roles),
                    **({"selected_products": selected_products} if selected_products else {}),
                    **({"product_candidates": product_hints} if product_hints and not selected_products else {}),
                },
                trace,
            )
        trace.record("chat_workflow_total", workflow_started, output_excerpt="completed")
        # Workflow-bound entities are chosen by the existing semantic rewrite,
        # not by a lexical guess before the task has been resolved.
        if not resolution:
            resolution = result.get("product_resolution")
        if resolution:
            trace.record("erp_product_resolution", time.perf_counter(), output_excerpt=json.dumps({
                "status": resolution["status"], "matched_by": resolution["matched_by"],
                "product_ids": [p["id"] for p in resolution.get("products", [])],
                "candidate_ids": [p["id"] for p in resolution.get("candidates", [])]}, ensure_ascii=False))
            result = {**result, "product_resolution": resolution,
                      "_conversation_state": {**result.get("_conversation_state", {}),
                                              "product_resolution": resolution}}
        if selected_products:
            result = {**result, "_conversation_state": {**result.get("_conversation_state", {}),
                "product_selection": {"products": selected_products,
                    "fetched_at": datetime.now(UTC).isoformat(),
                    "explicit_selection": resolution["matched_by"] == "selection"}}}
        if not (result.get("_conversation_state") or {}).get("requests") or not any(
            r["turn_id"] == user_message_id for r in result["_conversation_state"]["requests"]
        ):
            saved_memory = completed_memory({"current_turn_id": user_message_id, "question": question,
                "history": history, "conversation_memory": memory, "selected_products": selected_products,
                "on_date": on_date or date.today(), "date_supplied": on_date is not None}, result)
            result = {**result, "_conversation_state": {**result.get("_conversation_state", {}), **saved_memory}}
        persist_started = time.perf_counter()
        trace.record("chat_pre_persist_total", request_started, output_excerpt="completed")
        async with self.uow_factory() as uow:
            reply_id = await uow.chat.save_exchange(
                session_id, question, {**result, "_user_message_id": user_message_id}
            )
            if result.get("needs_expert"):
                await uow.chat.set_session_status(session_id, "pending_expert")
            trace.record("chat_save_exchange", persist_started, output_excerpt="completed")
            await uow.save_trace(trace)
            await uow.chat.release_session_lock(session_id)
            await uow.commit()
        log.info("chat_request_total trace_id=%s total_ms=%d persistence_ms=%d", trace.trace_id,
                 round((time.perf_counter() - request_started) * 1000),
                 round((time.perf_counter() - persist_started) * 1000))
        return {**{k: v for k, v in result.items() if not k.startswith("_")},
                "session_id": session_id, "message_id": reply_id}

    async def history(self, session_id: str, user_id: int | None = None, can_review: bool = False) -> dict:
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_session(session_id)
            if chat is None:
                raise NotFound("Chat session not found")
            reviewer = (
                can_review
                and chat.user_id != user_id
                and await uow.chat.has_reviewable_messages(session_id)
            )
            check_owner(chat, user_id, reviewer=reviewer)
            messages = await uow.chat.messages_with_citations(session_id)
            return {"session_id": session_id, "title": chat.title, "status": chat.status, "messages": messages}

    async def expert_review(
        self,
        session_id: str,
        message_id: str,
        reviewed_answer: str,
        reviewer_id: int,
        approved: bool,
        reason: str | None = None,
        citations: list[dict] | None = None,
    ) -> dict:
        if not approved and not (reason or "").strip():
            raise InvalidInput("A rejection reason is required")
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_session(session_id, lock=True)
            message = await uow.chat.get_message(message_id, lock=True)
            if chat is None or message is None or message.session_id != session_id or message.role != "assistant":
                raise NotFound("Assistant message not found in this session")
            if message.review_status in {"approved", "rejected"}:
                raise Conflict("This answer has already been reviewed")
            original_citations = await uow.chat.citations_for(message_id)
            edited = approved and bool(reviewed_answer.strip()) and reviewed_answer.strip() != message.content.strip()
            if edited and original_citations and not citations:
                raise InvalidInput("An edited legal answer requires its own citations")
            basis = citations if edited else original_citations
            if approved:
                for citation in basis or []:
                    source = await uow.chat.legal_basis(citation.get("chunk_id"))
                    check_legal_basis(source, citation.get("quote", ""), date.today())
            now = datetime.now(UTC)
            await uow.chat.record_review_decision(message_id, reviewer_id, approved, reason, now)
            corrected_id = None
            if edited:
                corrected_id = await uow.chat.add_expert_answer(
                    session_id, message_id, reviewed_answer.strip(), reviewer_id, now, citations or []
                )
            await uow.chat.add_review(message_id, corrected_id, reviewer_id, approved, reason)
            status = "pending_expert" if await uow.chat.pending_count(session_id) else "active"
            await uow.chat.set_session_status(session_id, status)
            await uow.commit()
            return {"session_id": session_id, "message_id": message_id, "status": status, "approved": approved}

    async def feedback(
        self, session_id: str, message_id: str, user_id: int | None, is_correct: bool, note: str | None
    ) -> dict:
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_session(session_id, lock=True)
            if chat is None:
                raise NotFound("Chat session not found")
            check_owner(chat, user_id)
            message = await uow.chat.get_message(message_id, lock=True)
            if message is None or message.session_id != session_id or message.role not in {"assistant", "expert"}:
                raise NotFound("Answer not found in this session")
            await uow.chat.set_feedback(message_id, is_correct, note)
            status = chat.status
            if not is_correct:
                target_id = message.reply_to_message_id if message.role == "expert" else message.id
                if target_id and await uow.chat.flag_for_review(target_id):
                    status = "pending_expert"
                    await uow.chat.set_session_status(session_id, status)
            await uow.commit()
            return {"message_id": message_id, "is_correct": is_correct, "status": status}

    async def sessions(self, user_id: int | None, page: int, size: int) -> dict:
        async with self.uow_factory() as uow:
            items = await uow.chat.list_sessions(user_id, (page - 1) * size, size)
        return {"items": items, "page": page, "size": size}

    async def review_queue(self, status: str, page: int, size: int) -> dict:
        async with self.uow_factory() as uow:
            items = await uow.chat.review_queue(status, (page - 1) * size, size)
        return {"items": items, "page": page, "size": size}
