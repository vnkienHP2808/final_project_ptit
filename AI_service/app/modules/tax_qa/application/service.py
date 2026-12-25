"""Chat use cases. Transactions are explicit; HTTP and ORM stay in adapters."""

import asyncio
import json
import logging
import time
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

from app.modules.tax_qa.application.attachments import file_out
from app.modules.tax_qa.application.ports import CompanyReader, ProductReader, QAWorkflow, UnitOfWorkFactory
from app.modules.tax_qa.domain.applicability import confirmed_company_context
from app.modules.tax_qa.domain.chat import check_legal_basis, check_owner
from app.modules.tax_qa.domain.clarification import asking
from app.modules.tax_qa.domain.company_profile import company_labels, company_view
from app.modules.tax_qa.domain.conversation_memory import completed_memory
from app.modules.tax_qa.domain.memory import address_lead, apply_address, memory_confirmation
from app.modules.tax_qa.domain.product_resolution import (
    references,
    resolve_candidates,
    search_scope,
    should_search,
)
from app.modules.tax_qa.domain.products import product_snapshot
from app.shared.errors import Conflict, InvalidInput, NotFound, ServiceUnavailable
from app.shared.langsmith_tracing import flow_run
from app.shared.tracing import TraceContext

log = logging.getLogger(__name__)
CATALOG_PAGE = 100  # the ERP reader's largest page
CATALOG_MAX_PAGES = 50  # guard: a one-company catalog above 5,000 products is cut, never read without end


class ChatService:
    def __init__(self, uow_factory: UnitOfWorkFactory, workflow: QAWorkflow, history_max_turns: int,
                 product_reader: ProductReader | None = None, session_lock_seconds: float = 70.0,
                 company_reader: CompanyReader | None = None, memory: Any = None, web_lookup: Any = None) -> None:
        self.uow_factory = uow_factory
        self.workflow = workflow
        self.history_max_turns = history_max_turns
        self.product_reader = product_reader
        self.session_lock_seconds = session_lock_seconds
        self.company_reader = company_reader
        self.memory = memory  # MemoryService (research 2026-11-17); None keeps the turn memory-free
        self.web_lookup = web_lookup  # WebLookup: the "Tìm thêm trên web" button (23/11); None never offers it
        self._tasks: set[asyncio.Task] = set()

    def _background(self, coroutine) -> None:
        """Run learning after the answer is saved; a reference is kept so the task is not collected mid-run."""
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _erp_company(self) -> dict:
        """The ERP tax profile codes, {} when the ERP cannot be read (the turn still answers without one)."""
        try:
            return await self.company_reader.company_context()
        except Exception:  # noqa: BLE001 - any ERP failure means no profile, never a failed turn
            log.warning("ERP company profile unreadable", exc_info=True)
            return {}

    async def company_profile(self) -> dict:
        """The company's tax profile for the assistant bar (every role reads it; only the owner edits it in the ERP)."""
        return company_view(await self._erp_company() if self.company_reader is not None else {})

    async def product_catalog(self) -> dict:
        if self.product_reader is None:
            raise ServiceUnavailable("Chưa cấu hình kết nối dữ liệu sản phẩm ERP.")
        # The picker filters this list in the browser, so it must hold the whole catalog, not the first page:
        # read 100 at a time by id (the reader's page size) until a short page.
        products, after_id = [], 0
        for _ in range(CATALOG_MAX_PAGES):
            page = await self.product_reader.products({"limit": CATALOG_PAGE, "after_id": after_id})
            products.extend(page)
            if len(page) < CATALOG_PAGE:
                break
            after_id = page[-1]["id"]
        return {"items": [product_snapshot(p) for p in products]}

    async def ask(
        self, session_id: str, question: str, company_context: dict, user_id: int | None, on_date: date | None = None,
        product_ids: list[int] | None = None, roles: tuple[str, ...] | list[str] = (), use_memory: bool = True,
        file_ids: list[str] | None = None,
    ) -> dict:
        request_started = time.perf_counter()
        trace = TraceContext(flow="tax_qa", session_id=session_id)
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_or_create_session(session_id, user_id, company_context, question)
            check_owner(chat, user_id)
            attached = []
            if file_ids:  # spec 2026-11-30-chat-file-attachments §2.2: the files this question is about, in its order
                wanted = list(dict.fromkeys(file_ids))
                found = {f.id: f for f in await uow.chat.session_files(session_id, wanted)}
                if len(found) != len(wanted):
                    raise InvalidInput("File đính kèm không còn, hãy đính kèm lại.", code="attachment_not_found")
                attached = [{"label": f"F{n}", "id": found[i].id, "name": found[i].name, "kind": found[i].kind,
                             "content": found[i].content} for n, i in enumerate(wanted, 1)]
            now = datetime.now(UTC)
            if not await uow.chat.acquire_session_lock(
                session_id, now + timedelta(seconds=self.session_lock_seconds), now
            ):
                raise Conflict("Phiên chat đang xử lý một câu hỏi khác; vui lòng chờ.", code="session_busy")
            history = await uow.chat.recent_history(session_id, self.history_max_turns)
            # The company's profile in the ERP is the one source (spec 2026-11-17-company-profile-design): what the
            # client sends is ignored once the ERP is connected. Without an ERP reader the older per-session context
            # stays. A statement in the conversation still refines the type for its turns (applicability).
            base = (company_labels(await self._erp_company()) if self.company_reader is not None
                    else company_context or chat.company_context or {})
            context = confirmed_company_context({"question": question, "history": history, "company_context": base})
            if context != (chat.company_context or {}):
                # Reuse the repository's existing profile update in the same owned transaction.
                await uow.chat.get_or_create_session(session_id, user_id, context, question)
            await uow.commit()
        memory_context = None
        if self.memory is not None:
            started = time.perf_counter()
            memory_context = await self.memory.turn_context(user_id, question, session_id, use_memory)
            trace.record("user_memory", started, output_excerpt=json.dumps({
                "address": memory_context.get("address"), "notes": len(memory_context.get("notes", [])),
                "habits": len(memory_context.get("habits", [])), "recent": len(memory_context.get("recent", [])),
                "history": [h["session_id"] for h in memory_context.get("history", [])],
                "saved": [s["content"] for s in memory_context.get("saved", [])],
                "forgotten": memory_context.get("forgotten", []), "refused": memory_context.get("refused", False),
                "temporary": not use_memory, "cases": [c["id"] for c in memory_context.get("cases", [])]},
                ensure_ascii=False))
        try:
            return await self._answer(session_id, question, on_date, product_ids, history, context, trace,
                                      request_started, roles, memory_context=memory_context, user_id=user_id,
                                      use_memory=use_memory, attached=attached)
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
        roles: tuple[str, ...] | list[str] = (), memory_context: dict | None = None, user_id: int | None = None,
        use_memory: bool = True, attached: list[dict] | None = None,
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
        if attached:  # which files, never their text
            trace.record("chat_attachments", time.perf_counter(), output_excerpt=json.dumps(
                {"files": [{"id": f["id"], "kind": f["kind"], "chars": len(f["content"])} for f in attached]}))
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
                    "user_id": user_id,
                    **({"user_memory": memory_context} if memory_context else {}),
                    **({"selected_products": selected_products} if selected_products else {}),
                    **({"product_candidates": product_hints} if product_hints and not selected_products else {}),
                    **({"attached_files": attached} if attached else {}),
                },
                trace,
            )
        trace.record("chat_workflow_total", workflow_started, output_excerpt="completed")
        result = addressed(result, (memory_context or {}).get("address"))
        result = with_memory(result, memory_context)
        if not use_memory:
            result = {**result, "_memory_excluded": True}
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
        if result.get("web_sources"):  # shown again when the conversation is reopened
            result = {**result, "_conversation_state": {**result.get("_conversation_state", {}),
                                                        "web_sources": result["web_sources"]}}
        if (result.get("_web_missing") and not result.get("web_sources") and self.web_lookup is not None
                and self.web_lookup.ready):
            # what the corpus lacked, kept for the search the user may ask for under this answer
            result = {**result, "web_search_available": True,
                      "_conversation_state": {**result.get("_conversation_state", {}),
                                              "web_offer": {"missing": result["_web_missing"]}}}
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
        if attached:  # the chips under the question when the conversation is reopened
            result = {**result, "_user_files": [{"id": f["id"], "name": f["name"]} for f in attached]}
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
        if self.memory is not None and user_id is not None and (memory_context or {}).get("enabled"):
            # After the answer is saved: index the question, keep what will still hold later, re-learn habits
            # lượt có file: câu trả lời có thể chứa dữ kiện của file, bộ nhớ chỉ học từ câu hỏi (spec §2.3)
            # (spec 2026-12-08-store-figures-design: nor the shop's figures of an answer read from the ERP)
            answer = "" if attached or result.get("intent") == "business_data" else (result.get("answer") or "")
            self._background(self.memory.after_turn(user_id, question, answer, user_message_id,
                                                    memory_context.get("_embedding")))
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
            if chat.user_id != user_id:  # a reviewer: the cards' buttons answer only to the owner
                messages = [{k: v for k, v in m.items() if k != "actions"} for m in messages]
            # the chips of the files still attached (spec 2026-11-30-chat-file-attachments §2.1), never their text
            files = [file_out(f) for f in await uow.chat.session_files(session_id)]
            return {"session_id": session_id, "title": chat.title, "status": chat.status, "messages": messages,
                    "files": files}

    async def delete_session(self, session_id: str, user_id: int | None) -> None:
        """The owner deletes a conversation with its messages, citations and reviews (they cascade). A reviewer may
        read another user's session, never delete it; a session still answering a turn is refused (session_busy)."""
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_session(session_id)
            if chat is None:
                raise NotFound("Chat session not found")
            check_owner(chat, user_id)
            if not await uow.chat.delete_session(session_id, datetime.now(UTC)):
                raise Conflict("Cuộc trò chuyện đang trả lời, hãy thử lại sau khi trả lời xong.", code="session_busy")
            await uow.commit()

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
            asked = await self._question_of(uow, message) if edited else None
            status = "pending_expert" if await uow.chat.pending_count(session_id) else "active"
            await uow.chat.set_session_status(session_id, status)
            await uow.commit()
        if asked is not None and self.memory is not None:
            # Only an expert's correction teaches every account (research §4.3, system-wide tier)
            self._background(self.memory.add_case(message_id, asked, message.content, reviewed_answer.strip(), reason,
                                                  reviewer_id))
        return {"session_id": session_id, "message_id": message_id, "status": status, "approved": approved}

    @staticmethod
    async def _question_of(uow, message) -> str | None:
        """The user's question an answer replied to: an expert answer links its original; an assistant answer is the
        reply to the latest user message before it in the session (assistant messages keep no reply_to link)."""
        if message.reply_to_message_id:
            asked = await uow.chat.get_message(message.reply_to_message_id)
            if asked is not None and asked.role == "user":
                return asked.content
        return await uow.chat.question_for(message.id)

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
            asked = await self._question_of(uow, message) if not is_correct and (note or "").strip() else None
            await uow.commit()
        if asked is not None and self.memory is not None:
            # "Cần xem lại" with a note: this user's memory learns it at once (research §4.3, personal tier)
            self._background(self.memory.learn(user_id, asked, message.content, message_id, note=note.strip()))
        return {"message_id": message_id, "is_correct": is_correct, "status": status}

    async def web_search(self, session_id: str, message_id: str, user_id: int | None) -> dict:
        """"Tìm thêm trên web" under an answer (23/11): the owner only, an answer that kept a missing part, one search
        whose results stay with the answer; asked again, the stored results come back without a new search."""
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_session(session_id)
            if chat is None:
                raise NotFound("Chat session not found")
            check_owner(chat, user_id)
            message = await uow.chat.get_message(message_id)
            if message is None or message.session_id != session_id or message.role != "assistant":
                raise NotFound("Answer not found in this session")
            state = await uow.chat.conversation_state(message_id)
            if "web_sources" in state:
                return {"message_id": message_id, "web_sources": state["web_sources"],
                        "missing_documents": (state.get("web_lookup") or {}).get("missing_documents", [])}
            offer = state.get("web_offer") or {}
            if not offer.get("missing"):
                raise Conflict("Câu trả lời này không có phần kho chưa có để tìm thêm.", code="nothing_to_search")
            if self.web_lookup is None or not self.web_lookup.ready:
                raise ServiceUnavailable("Tìm web chưa được bật.")
            question = await self._question_of(uow, message) or ""
        skus = [v["sku"] for p in (state.get("product_selection") or {}).get("products", [])
                for v in (p.get("variants") or []) if isinstance(v, dict) and isinstance(v.get("sku"), str)]
        trace = TraceContext()
        with flow_run(trace, "web_lookup", {"question": question, "missing": offer["missing"]}):
            found = await self.web_lookup.search(question, offer["missing"], skus, trace)  # no transaction held
        async with self.uow_factory() as uow:
            await uow.chat.update_conversation_state(message_id, {
                "web_sources": found["web_sources"],
                "web_lookup": {key: found[key] for key in ("query", "query_from", "missing_documents", "failed")
                               if key in found}})
            await uow.save_trace(trace)
            await uow.commit()
        return {"message_id": message_id, "web_sources": found["web_sources"],
                "missing_documents": found["missing_documents"]}

    async def sessions(self, user_id: int | None, page: int, size: int) -> dict:
        async with self.uow_factory() as uow:
            items = await uow.chat.list_sessions(user_id, (page - 1) * size, size)
        return {"items": items, "page": page, "size": size}

    async def review_queue(self, status: str, page: int, size: int) -> dict:
        async with self.uow_factory() as uow:
            items = await uow.chat.review_queue(status, (page - 1) * size, size)
        return {"items": items, "page": page, "size": size}


def addressed(result: dict, address: dict | None) -> dict:
    """The answer in the user's address (research 2026-11-17 §4.2): code-written and model-written texts alike."""
    if not address or (result.get("citation_check") or {}).get("streamed"):
        # A streamed reply was written in the address and the reader already saw it: stored as shown.
        return result
    out = dict(result)
    for key in ("answer", "clarification"):
        if isinstance(out.get(key), str):
            out[key] = apply_address(out[key], address)
    if isinstance(out.get("answer"), str) and out.get("status") != "error":
        out["answer"] = address_lead(out["answer"], address)
    if isinstance(out.get("caveats"), list):
        out["caveats"] = [apply_address(c, address) if isinstance(c, str) else c for c in out["caveats"]]
    return out


def with_memory(result: dict, context: dict | None) -> dict:
    """The memory side of the answer (memory v2): a code-written confirmation when the user's message changed the
    memory, and `memory` telling the page what was saved and which memories the answer used (ChatGPT "Memory
    updated" / "Memory sources")."""
    if not context:
        return result
    out = dict(result)
    address = context.get("address")
    line = memory_confirmation(context.get("saved", []), context.get("forgotten", []), context.get("refused", False))
    line += "".join(f" Em chưa ghi nhớ điều gì về \"{m}\"." for m in context.get("missing", []))
    if line.strip() and isinstance(out.get("answer"), str):
        out["answer"] = apply_address(line.strip(), address) + "\n\n" + out["answer"]
    used = {} if result.get("intent") == "business_data" else context  # code wrote that answer from the ERP
    out["memory"] = {
        "saved": [{"id": s["id"], "kind": s["kind"], "content": s["content"]} for s in context.get("saved", [])],
        "forgotten": list(context.get("forgotten", [])),
        "used": {"notes": list(used.get("notes", [])), "habits": list(used.get("habits", [])),
                 "cases": len(used.get("cases", [])), "recent": len(used.get("recent", [])),
                 "history": [{"session_id": h["session_id"], "title": h["title"], "date": h["date"]}
                             for h in used.get("history", [])]},
    }
    return out
