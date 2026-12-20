"""Opt-in node decorators; the baseline node group is unchanged when disabled."""

import logging
import time
from dataclasses import replace

from app.modules.tax_qa.domain.applicability import business_type
from app.modules.tax_qa.domain.citations import split_claims
from app.modules.tax_qa.domain.clarification import asked_field, asking, clarification_answer
from app.modules.tax_qa.domain.query import is_clarification_reply
from app.modules.tax_qa.workflows.nodes.common import ONLY_VERIFIED_CAVEAT, response, without_basis
from app.modules.tax_qa.workflows.statement_answer import retain_statement_evidence
from app.modules.tax_qa.workflows.support_certificate import remap_coverage
from app.shared.errors import JevUnavailableError

log = logging.getLogger(__name__)


class JevRetrieval:
    def __init__(self, real, guard, settings, trace) -> None:
        self.real, self.guard, self.settings, self.trace = real, guard, settings, trace

    async def hybrid_search(self, *args, **kwargs):
        return await self.real.hybrid_search(*args, **kwargs)

    async def rerank(self, query, candidates, top_k=None):
        started = time.perf_counter()
        try:
            ranked = await self.guard.jev_rerank_chunks(query, candidates, top_k or self.settings.rerank_top_k,
                                                        self.trace)
        except JevUnavailableError as exc:
            # 13/11 retail_044: one JEV timeout here failed the whole turn. The local ranking is the one every
            # JEV-off run uses; its passages carry the flag so the relevance gate keeps the cosine scale.
            # jev_fallback_local_rerank off: the fused order at once (the local ranking mostly times out, Báo cáo).
            local = getattr(self.settings, "jev_fallback_local_rerank", True)
            log.warning("JEV ranking failed, %s: %s",
                        "local ranking used instead" if local else "fused search order kept", exc)
            if self.trace is not None:
                self.trace.record("jev_rerank_fallback", started, output_excerpt=str(exc)[:200])
            extra = {} if local else {"local": False}
            ranked = [replace(c, jev_fallback=True) for c in await self.real.rerank(query, candidates, top_k, **extra)]
        if capture := getattr(self.real, "capture_ranking", None):
            capture(ranked)
        return ranked

    async def expand_context(self, *args, **kwargs):
        return await self.real.expand_context(*args, **kwargs)

    async def companion_tokens(self, *args, **kwargs):
        lookup = getattr(self.real, "companion_tokens", None)
        return await lookup(*args, **kwargs) if lookup else 0

    async def augment_forms(self, chunks, *args, **kwargs):
        if augment := getattr(self.real, "augment_forms", None):
            return await augment(chunks, *args, **kwargs)
        return chunks

    async def passages_by_path(self, *args, **kwargs):
        if lookup := getattr(self.real, "passages_by_path", None):
            return await lookup(*args, **kwargs)
        return []

    async def ended_passages(self, *args, **kwargs):
        if lookup := getattr(self.real, "ended_passages", None):
            return await lookup(*args, **kwargs)
        return []

    async def article_parts(self, *args, **kwargs):
        if lookup := getattr(self.real, "article_parts", None):
            return await lookup(*args, **kwargs)
        return []

    async def passages_by_id(self, *args, **kwargs):
        if lookup := getattr(self.real, "passages_by_id", None):
            return await lookup(*args, **kwargs)
        return []

    def consolidated_copies(self):
        lookup = getattr(self.real, "consolidated_copies", None)
        return lookup() if lookup else {}

    async def known_documents(self, numbers):
        # search_web marks which web documents the corpus holds; without it every one read "chưa có trong kho" (22/11)
        if lookup := getattr(self.real, "known_documents", None):
            return await lookup(numbers)
        return set()

    async def documents_in_force(self, *args, **kwargs):
        if lookup := getattr(self.real, "documents_in_force", None):
            return await lookup(*args, **kwargs)
        return []

    async def augment_tax_basis(self, chunks, *args, **kwargs):
        if augment := getattr(self.real, "augment_tax_basis", None):
            return await augment(chunks, *args, **kwargs)
        return chunks

    async def augment_requested_articles(self, chunks, *args, **kwargs):
        if augment := getattr(self.real, "augment_requested_articles", None):
            return await augment(chunks, *args, **kwargs)
        return chunks


def decorate(nodes, deps, trace):
    guard = deps.jev

    async def classify_intent(state):
        result = await guard.jev_route_and_guard(state, trace)
        intent = result["intent"]
        return {
            "intent": intent,
            "tax_type": result["tax_type"],
            "source_type": "user_guide" if intent == "system_action" else "legal",
            "jev_route": result,
        }

    async def check_missing(state):
        if deps.prompts.answer in {"v16", "v17", "v18", "v19"}:
            # The typed case assessment owns clarification, with source/fact
            # provenance. Avoid a second independent decision asking first.
            return {}
        if is_clarification_reply(state):
            return {}  # Let the grounded generator resolve the reply, with full verification afterwards.
        if state.get("source_type") == "user_guide" or not state.get("context_chunks"):
            return {}
        result = await guard.jev_route_and_guard(state, trace)
        if not result["needs_clarification"]:
            return {}
        field = result["missing_field"]
        if field == "business_type" and business_type(state) is not None:
            return {}  # A provider decision cannot erase a confirmed user choice.
        if any(asked_field(m) == field for m in state.get("history", [])[-4:] if m.get("role") == "assistant"):
            return {}  # Generation and source verification must still validate the reply.
        return {
            "response": response(
                state,
                answer=clarification_answer(field),
                confidence=0.3,
                **asking(field),
                status="needs_clarification",
            ),
        }

    def with_verification(base, *, final=False):
        async def verify(state):
            update = await base(state)
            merged = {**state, **update}
            answer = merged.get("answer") or {}
            if (
                update.get("validation_error")
                or answer.get("insufficient_context")
                or answer.get("needs_clarification")
            ):
                return update
            if not answer.get("answer") or not answer.get("citations"):
                return update
            bad = await guard.jev_verify_citations(merged, answer, trace)
            report = {
                **(merged.get("citation_check") or {}),
                "jev_checked": True,
                "jev_claims_failed": len(bad),
                "jev_claim_threshold": deps.settings.jev_claim_noul_threshold,
            }
            if not bad:
                return {**update, "citation_check": report, "jev_verification_pending": False}
            if final:
                if (deps.prompts.support in {"v15", "v16", "v17", "v18"} and merged.get("request_units")
                        and answer.get("evidence_bindings") and report.get("support_checked")):
                    retained = [i for i in range(1, len(split_claims(answer["answer"])) + 1) if i not in bad]
                    if retained:
                        kept = retain_statement_evidence(answer, retained,
                                                         list(range(1, len(answer.get("caveats", [])) + 1)))
                        kept["system_caveats"] = list(dict.fromkeys(
                            [*kept.get("system_caveats", []), ONLY_VERIFIED_CAVEAT]))
                        report.update(remap_coverage(report.get("request_checks", []),
                                                     {old: new for new, old in enumerate(retained, 1)}, kept),
                                      jev_original_claims_failed=len(bad), jev_claims_failed=0,
                                      pre_prune_claims_checked=report.get("claims_checked"),
                                      claims_checked=len(retained), claims_failed=0,
                                      jev_subset_retained=True)
                        if trace is not None:
                            import json
                            import time
                            trace.record("jev_verified_subset_retained", time.perf_counter(),
                                         output_excerpt=json.dumps({"retained": retained, "dropped": sorted(bad)}))
                        return {**update, "answer": kept, "citation_check": report,
                                "jev_verification_pending": False}
                return {**update, "answer": without_basis(answer), "citation_check": report}
            return {
                **update,
                "citation_check": report,
                "jev_verification_pending": True,
                "failed_claims": sorted(set(merged.get("failed_claims", [])) | bad),
                "validation_error": (
                    f"JEV chưa xác nhận các nhận định {sorted(bad)}; bỏ suy diễn hoặc hỏi dữ kiện cần thiết."
                ),
            }

        return verify

    return {
        **nodes,
        "classify_intent": classify_intent,
        "check_missing": check_missing,
        "verify_support": with_verification(nodes["verify_support"]),
        "verify_kept": with_verification(nodes["verify_kept"], final=True),
    }
