"""Verification steps of the tax Q&A workflow."""

import json
import time
from dataclasses import asdict
from datetime import date
from typing import Any

from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.domain.answer_requirements import format_requirements
from app.modules.tax_qa.domain.applicability import application_risks, business_type
from app.modules.tax_qa.domain.citations import (
    check_quotes,
    normalize,
    quote_in_source,
    source_quote_blocks,
    source_quote_blocks_v2,
    split_claims,
    text_labels,
    unsupported_absence_claims,
)
from app.modules.tax_qa.domain.clarification import CASE_FIELD_GUIDE, CHECK_CLARIFICATION_GUIDE
from app.modules.tax_qa.domain.evidence import EvidenceBindingError, validate_evidence_bindings
from app.modules.tax_qa.domain.evidence_scope import evidence_scope_risks
from app.modules.tax_qa.domain.polarity import polarity_risks, revenue_focuses
from app.modules.tax_qa.domain.query import answered_product_field
from app.modules.tax_qa.domain.request_profiles import request_contract, review_criteria
from app.modules.tax_qa.domain.source_integrity import formula_subject_failures
from app.modules.tax_qa.workflows.case_plan import (
    CASE_PLAN_CHECK_RULE,
    describe_violations,
    enforce_plan,
    format_case_plan,
)
from app.modules.tax_qa.workflows.case_resolution import (
    CASE_INSTRUCTIONS,
    CaseClarification,
    case_context,
    checked_clarification,
    fact_sources,
    per_part_case_instructions,
    with_case_checks,
)
from app.modules.tax_qa.workflows.cit_rate_answer import PART_LABELS, section_coverage
from app.modules.tax_qa.workflows.nodes.common import (
    INSUFFICIENT_CONFIDENCE_CAP,
    LABEL_REF,
    ONLY_VERIFIED_CAVEAT,
    UNVERIFIED_CAVEAT,
    conversation_context,
    format_context,
    format_history,
    format_request_company,
    without_basis,
)
from app.modules.tax_qa.workflows.per_part import plan_violations, unit_outcomes, violating_claims
from app.modules.tax_qa.workflows.request_coverage import (
    INSTRUCTIONS,
    answer_fingerprint,
    coverage_report,
    coverage_schema,
)
from app.modules.tax_qa.workflows.schemas import ExplanationSupportResult, SupportResult
from app.modules.tax_qa.workflows.state import TaxQAState
from app.modules.tax_qa.workflows.statement_answer import retain_statement_evidence, statement_evidence_cards
from app.modules.tax_qa.workflows.support_certificate import certificate, reuse_certificate
from app.modules.tax_qa.workflows.support_contract import (
    ProviderSupportResult,
    statement_support_schema,
    support_schema,
)
from app.modules.tax_qa.workflows.unit_support import UnitProviderSupport, unit_support_schema
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError
from app.shared.tracing import TraceContext


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    gateway, settings = deps.gateway, deps.settings
    versions = deps.prompts or PromptVersions()

    def checker_clarification(state, result, field):
        context = state.get("context_chunks", [])
        if versions.support in {"v17", "v18"}:  # the [Q#] numbering the checker was shown
            context = [{**c, "quote_choices": source_quote_blocks_v2(c["content"])} for c in context]
        written = getattr(result, "case_clarification", None)
        try:
            written = CaseClarification.model_validate(written) if written else None
        except ValueError:
            written = None
        view, fallback = checked_clarification(written, field, {**state, "context_chunks": context})
        if trace is not None:
            trace.record("case_clarification", time.perf_counter(), prompt_version="checker",
                         output_excerpt=json.dumps({"field": field, "written": view is not None,
                                                    "fallback_reason": fallback}, ensure_ascii=False))
        return view

    def claim_units(answer):
        return (answer.get("evidence_bindings") or {}).get("claim_units") or []

    def per_part(answer):
        return versions.support == "v18" and (answer.get("evidence_bindings") or {}).get("claim_units") is not None

    def code_drops(state, answer, checks) -> tuple[set[int], set[int]]:
        """Claims and caveats code removes on the checker's case view (layers 1–2): no model can repair them, so
        they are pruned in place, never retried."""
        if not checks or not per_part(answer) or set(unit_outcomes(checks, claim_units(answer)).values()) == {
                "no_source"}:
            return set(), set()
        known_text = "\n".join(t for k, t in fact_sources(state).items() if k.startswith(("user:", "company:")))
        return (set(violating_claims(answer, checks, known_text=known_text)),
                set(violating_claims(answer, checks, known_text=known_text, surface="caveats")))

    def pruned_by_code(answer, result, claims, caveats):
        """The answer without the code drops, and the checker's verdicts renumbered to match it."""
        kept = [n for n in range(1, len(split_claims(answer.get("answer", ""))) + 1) if n not in claims]
        kept_caveats = [n for n in range(1, len(answer.get("caveats", [])) + 1) if n not in caveats]
        to_claim = {old: new for new, old in enumerate(kept, 1)}
        to_caveat = {old: new for new, old in enumerate(kept_caveats, 1)}

        def issues(items):
            return [i.model_copy(update={"claim_id": to_claim[i.claim_id]}) for i in items if i.claim_id in to_claim]

        def verdicts(items, ids):
            return [{**v, "item_id": ids[v["item_id"]]} for v in items if v["item_id"] in ids]

        def coverage(check):
            ids = [to_claim[i] for i in check.get("claim_ids", []) if i in to_claim]
            if check.get("status") == "answered" and not ids:
                return {**check, "status": "unverified", "claim_ids": [], "label": "", "quote": ""}
            return {**check, "claim_ids": ids}

        update = {"checked_claims": [to_claim[n] for n in result.checked_claims if n in to_claim],
                  "unsupported_claims": [to_claim[n] for n in result.unsupported_claims if n in to_claim],
                  "unsupported_caveats": [to_caveat[n] for n in result.unsupported_caveats if n in to_caveat],
                  "source_conflicts": issues(result.source_conflicts),
                  "unresolved_conditions": issues(result.unresolved_conditions),
                  "omission_checks": issues(getattr(result, "omission_checks", [])),
                  "claim_evidence": verdicts(getattr(result, "claim_evidence", []), to_claim),
                  "caveat_evidence": verdicts(getattr(result, "caveat_evidence", []), to_caveat),
                  "request_checks": [coverage(c) for c in getattr(result, "request_checks", [])]}
        result = result.model_copy(update={k: v for k, v in update.items() if hasattr(result, k)})
        return retain_statement_evidence(answer, kept, kept_caveats), result

    def asks_instead(answer):
        """Spec §3: every claim pruned while a part still waits for a fact ⇒ that part's question, as in v18."""
        field = answer.get("pending_field")
        if not (per_part(answer) and field):
            return None
        view = answer.get("clarification_view")
        return {"answer": "", "citations": [], "caveats": [], "confidence": .3, "needs_clarification": True,
                "missing_field": field, "insufficient_context": False,
                "case_assessments": answer.get("case_checks") or answer.get("case_assessments") or [],
                "clarification_view": view if view and view.get("field") == field else None}

    def gate_case(state, answer, result, report, *, final=False):
        if (versions.support not in {"v16", "v17", "v18"} or state.get("source_type") == "user_guide"
                or state.get("intent") == "system_action"):
            return None
        checks = result.case_checks
        report["case_checks"] = checks
        if trace is not None:
            for check in checks:
                trace.record("case_verification", time.perf_counter(), prompt_version="v1",
                             output_excerpt=json.dumps(check, ensure_ascii=False))
        statuses = {c["unit_id"]: c["status"] for c in checks}
        result.request_checks = [{**c, "status": "source_missing" if statuses.get(c.get("unit_id"))
            == "source_missing" else "unverified", "claim_ids": [], "label": "", "quote": ""}
            if statuses.get(c.get("unit_id")) in {"missing_facts", "source_missing"} else c
            for c in result.request_checks]
        report.update(coverage_report(result.request_checks))
        missing = [condition for check in checks for condition in check["conditions"]
                   if condition["state"] == "unknown"]
        if per_part(answer) and set(unit_outcomes(checks, claim_units(answer)).values()) != {"no_source"}:
            # Spec §3, §5: one unit without a source or missing a fact no longer replaces the whole answer. The
            # caller prunes the code-layer drops on the checker's case view (code_drops) in place.
            code_claims, _ = code_drops(state, answer, checks)
            remaining = (set(range(1, len(split_claims(answer.get("answer", ""))) + 1)) - code_claims
                         - set(result.unsupported_claims))
            field = missing[0]["field"] if missing else None
            # Nothing left to say beside a question, or a product fact the user just gave: the v18 paths below.
            if remaining and not (field and answered_product_field(state, field)):
                if field:
                    # The checker's case view decides which fact is asked (spec §3).
                    view = answer.get("clarification_view")
                    if not view or view.get("field") != field:
                        view = checker_clarification(state, result, field)
                    answer.update(pending_field=field, clarification_view=view)
                answer["case_checks"] = checks
                return None
        update = {"citation_check": report, "support_certificate": {}}
        if missing:
            field = missing[0]["field"]
            if answered_product_field(state, field):
                if final or state.get("retry_count", 0) >= 1:
                    return {**update, "answer": without_basis(answer), "validation_error": None}
                return {**update, "validation_error": "Dữ kiện vừa được xác nhận; đánh giá lại nhánh "
                        "áp dụng thay vì hỏi lặp cùng field.", "support_check_pending": True,
                        "failed_claims": list(range(1, len(split_claims(answer.get("answer", ""))) + 1))}
            asked = {"answer": "", "citations": [], "caveats": [], "confidence": .3,
                     "needs_clarification": True, "missing_field": field, "insufficient_context": False,
                     "case_assessments": checks}
            if versions.answer in {"v18", "v19"}:
                asked["clarification_view"] = checker_clarification(state, result, field)
            return {**update, "answer": asked, "validation_error": None, "failed_claims": [],
                "support_check_pending": False, "conditional_retry_pending": False}
        if "source_missing" in statuses.values():
            if final or state.get("retry_count", 0) >= 1:
                return {**update, "answer": without_basis(answer), "validation_error": None,
                        "support_check_pending": False}
            return {**update, "retrieval_repair_units": [uid for uid, value in statuses.items()
                if value == "source_missing"], "support_check_pending": True,
                "validation_error": "Thiếu căn cứ để xác định nhánh áp dụng; cần truy xuất bổ sung có giới hạn.",
                "failed_claims": list(range(1, len(split_claims(answer.get("answer", ""))) + 1))}
        return None

    def gate_application(state, answer, *, final=False):
        risks = application_risks(state, answer)
        if not risks:
            return None
        report = {**(state.get("citation_check") or {}), "applicability_guard": [asdict(r) for r in risks]}
        fields = {r.field for r in risks}
        if not any(r.mismatch for r in risks) and len(fields) == 1 and state.get("retry_count", 0) >= 1:
            return {
                "answer": {
                    **answer,
                    "answer": "",
                    "citations": [],
                    "caveats": [],
                    "confidence": INSUFFICIENT_CONFIDENCE_CAP,
                    "needs_clarification": True,
                    "missing_field": next(iter(fields)),
                    "insufficient_context": False,
                    "force_expert": False,
                    "system_caveats": [],
                },
                "validation_error": None,
                "failed_claims": [],
                "citation_check": report,
            }
        if final:
            return {"answer": without_basis(answer), "citation_check": report}
        details = "; ".join(
            f"nhận định {r.claim_id}: [{r.label}] cần xác nhận {r.field}"
            + ("; dữ kiện đã có không thuộc đối tượng của nguồn" if r.mismatch else "")
            for r in risks
        )
        return {
            "validation_error": f"Chưa đủ dữ kiện để áp quy định cho người hỏi: {details}. "
            "Hỏi missing_field hoặc nêu rõ các nhánh có điều kiện, không tự chọn nhánh.",
            "failed_claims": sorted({r.claim_id for r in risks}),
            "citation_check": report,
        }

    def plan_in_force(state, answer) -> bool:
        return bool(state.get("case_plan") and not answer.get("needs_clarification")
                    and not answer.get("insufficient_context"))

    def trace_plan(event, state, violations, **extra):
        if trace is not None:
            trace.record(event, time.perf_counter(), output_excerpt=json.dumps(
                {"attempt": state.get("retry_count", 0), **extra,
                 "violations": [{"kind": v["kind"], "branch_ids": v.get("branch_ids") or [v["branch_id"]]}
                                for v in violations]}, ensure_ascii=False))

    def trace_masked_plan(state, answer):
        """An earlier error is answered first, so the plan is not enforced this attempt; record what it would have
        said (spec case-planning §5.4) so a plan violation hidden behind another retry is still visible."""
        if plan_in_force(state, answer) and (violations := plan_violations(
                answer, answer.get("case_assessments") or [], state["case_plan"])):
            trace_plan("case_plan_violations_masked", state, violations)

    async def validate_answer(state: TaxQAState) -> dict[str, Any]:
        answer = state.get("answer") or {}
        citations = answer.get("citations", [])
        text = str(answer.get("answer", ""))
        context = state.get("context_chunks", [])
        failed: set[str] = set()
        checked = 0
        error = None
        absence_failures = []
        if answer.get("needs_clarification"):
            if answered_product_field(state, answer.get("missing_field")):
                error = "Người dùng vừa cung cấp đặc tính sản phẩm được hỏi. Dùng thông tin đó để đối chiếu "
                error += "hoặc nêu giới hạn căn cứ; không lặp lại cùng câu hỏi làm rõ."
            elif answer.get("missing_field") == "details":
                error = (
                    "Không hỏi bổ sung chung chung khi chưa xác định dữ kiện quyết định. "
                    "Nếu nguồn thiếu thì báo insufficient_context; nếu đủ nguồn thì trả lời có trích dẫn."
                )
            elif answer.get("missing_field") == "business_type" and business_type(state) is not None:
                error = "Loại chủ thể đã được người dùng xác nhận; dùng dữ kiện đã có, không hỏi lại business_type."
            elif not answer.get("missing_field"):
                error = "thiếu mã dữ kiện cần bổ sung (missing_field) dù needs_clarification=true"
            elif answer.get("insufficient_context"):
                error = "không được đồng thời hỏi dữ kiện người dùng và báo kho thiếu chứng cứ"
        elif answer.get("insufficient_context"):
            pass  # the system shows its own "no basis" statement; nothing the model wrote here reaches the user
        elif not text.strip():
            error = "câu trả lời rỗng"
        else:
            try:
                validate_evidence_bindings(answer)
            except EvidenceBindingError as exc:
                return {"validation_error": str(exc), "failed_labels": [],
                        "failed_claims": list(range(1, len(split_claims(text)) + 1)),
                        "citation_check": {"evidence_binding_error": str(exc)}}
            quotes = check_quotes(citations, context)
            checked = quotes.checked
            known = {c["label"] for c in context}
            cited = {c.get("label") for c in citations}
            used = text_labels(text) | set().union(*(text_labels(c) for c in answer.get("caveats", [])))
            unknown, uncited = used - known, (used & known) - cited
            failed = {*quotes.failed_labels, *unknown, *uncited}
            problems = [quotes.describe()] if not quotes.ok else []
            if unknown and unknown - set(quotes.unknown_labels):
                problems.append(f"nhãn trong câu trả lời không có trong ngữ cảnh: {', '.join(sorted(unknown))}")
            if uncited:
                problems.append(f"nhãn trong câu trả lời thiếu mục trong citations: {', '.join(sorted(uncited))}")
            if problems:
                error = "; ".join(problems)
            elif not citations and state.get("intent") in {"tax_question", "accounting_question"}:
                error = "thiếu trích dẫn cho kết luận về thuế"
            elif absence_failures := unsupported_absence_claims(answer):
                error = (
                    f"Nhận định {absence_failures} suy rằng pháp luật không có quy định từ nguồn chưa nêu. "
                    "Chỉ nêu giới hạn của các đoạn nguồn được cung cấp, hoặc dẫn quy định trực tiếp xác nhận "
                    "không có nghĩa vụ; không suy miễn nghĩa vụ của doanh nghiệp từ quy định riêng cho hộ."
                )
        report = {
            "quotes_checked": checked,
            "quotes_failed": len(failed),
            "support_checked": False,
            "support_failed": 0,
            "retried": state.get("retry_count", 0) > 0,
        }
        if absence_failures:
            report["unsupported_absence_claims"] = absence_failures
        report.update(section_coverage(answer))
        if error is None and (formula_failures := formula_subject_failures(answer)):
            report["formula_subject_failures"] = formula_failures
            trace_masked_plan(state, answer)
            return {"validation_error": "Nhận định " + str(formula_failures) +
                    " đổi tên đại lượng ở vế trái công thức so với quote đã chọn. "
                    "Giữ đúng tên đại lượng trong nguồn; không đồng nhất hai chỉ tiêu khác nhau.",
                    "failed_claims": formula_failures, "failed_labels": [], "citation_check": report}
        if error is None and (risks := polarity_risks(answer, context)):
            report["polarity_guard"] = [asdict(r) for r in risks]
            trace_masked_plan(state, answer)
            return {
                "validation_error": "Sai phạm vi phủ định: "
                + "; ".join(
                    f"{r.surface} {r.item_id} loại trừ «{r.term}», nhưng câu nguồn [{r.label}] "
                    f"đặt thành phần này ngoài ngoặc loại trừ: «{r.quote}»"
                    for r in risks
                )
                + ". Giữ riêng từng ý bao gồm/không bao gồm hoặc trích nguyên văn định nghĩa.",
                "failed_claims": sorted({r.item_id for r in risks if r.surface == "answer"}),
                "failed_labels": [],
                "citation_check": report,
            }
        if error is None and (scope_risks := evidence_scope_risks(answer, context)):
            report["evidence_scope_guard"] = [asdict(r) for r in scope_risks]
            trace_masked_plan(state, answer)
            return {
                "validation_error": "; ".join(f"{r.surface} {r.item_id}, [{r.label}]: {r.reason}" for r in scope_risks),
                "failed_labels": sorted({r.label for r in scope_risks}),
                "failed_claims": sorted({r.item_id for r in scope_risks if r.surface == "answer"}),
                "citation_check": report,
            }
        plan_fix = {}
        if error is not None:
            trace_masked_plan(state, answer)
        elif plan_in_force(state, answer):
            violations = plan_violations(answer, answer.get("case_assessments") or [], state["case_plan"])
            if violations:
                report["case_plan_violations"] = violations
                if trace is not None:
                    trace.record("case_plan_violations", time.perf_counter(), output_excerpt=json.dumps(
                        {"attempt": state.get("retry_count", 0), "violations": violations}, ensure_ascii=False))
                if state.get("retry_count", 0) < 1:
                    # One answer retry naming each case (§5.4); a schema repair lost content live (022, 30/10).
                    # It runs before the support checker, which then never sees this attempt.
                    trace_plan("case_plan_retry_preempted_checker", state, violations)
                    return {"validation_error": describe_violations(violations, state["case_plan"]),
                            "failed_labels": [], "citation_check": report, "failed_claims": sorted(
                                {n for v in violations if v["kind"] == "merged_branches" for n in v["claims"]})}
                answer = enforce_plan(answer, violations, answer.get("case_assessments") or [], state["case_plan"])
                plan_fix = {"answer": answer}
        if error is None and (guarded := gate_application({**state, "citation_check": report}, answer)):
            return {"failed_labels": sorted(failed), "support_unchecked": False, "caveats_removed": False,
                    **plan_fix, **guarded}
        return {
            **plan_fix,
            "validation_error": error,
            "failed_labels": sorted(failed),
            "failed_claims": absence_failures,
            "support_unchecked": False,
            "caveats_removed": False,
            "citation_check": report,
        }

    async def check_support(state: TaxQAState, answer: dict[str, Any]) -> SupportResult | None:
        """Ask the checker whether the cited passages back the claims and the passages back the caveats."""
        support_version = versions.support
        if support_version in {"v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18"} and (
            state.get("source_type") == "user_guide" or state.get("intent") == "system_action"
        ):
            support_version = "v7"
        context = state.get("context_chunks", [])
        if support_version in {"v17", "v18"}:
            context = [{**c, "quote_choices": source_quote_blocks_v2(c["content"])} for c in context]
        by_label = {c["label"]: c for c in context}
        cited = [c for c in answer.get("citations", []) if c.get("label") in by_label]
        passages = "\n\n".join(
            f"[{c['label']}] {by_label[c['label']]['document_number']} — {by_label[c['label']]['structure_path']}\n"
            f"Quote đã chọn: {c.get('quote', '')}\nNội dung đoạn:\n{by_label[c['label']]['content']}"
            for c in cited
        )
        if support_version in {"v13", "v14", "v15", "v16", "v17", "v18"}:
            # The full content is already in all_passages. Repeating it for
            # every selected quote makes a multi-quote source dominate context.
            passages = "\n\n".join(
                f"[{label}] {by_label[label]['document_number']} — {by_label[label]['structure_path']}\n"
                + "\n".join(f"Quote đã chọn: {quote}" for quote in dict.fromkeys(
                    c.get("quote", "") for c in cited if c["label"] == label))
                for label in dict.fromkeys(c["label"] for c in cited)
            )
        bindings = answer.get("evidence_bindings") or {}
        caveats = "\n".join(f"{n}. {text}" for n, text in enumerate(answer.get("caveats", []), start=1))
        focuses = revenue_focuses(answer, context)
        claims = []
        for n, text in enumerate(split_claims(answer.get("answer", "")), 1):
            claims.append(f"{n}. {text}")
            if support_version in {"v14", "v15", "v16", "v17", "v18"}:
                assigned = bindings.get("claims", [])
                claims.append(f"   Citation indices cho ý này: {assigned[n - 1] if n <= len(assigned) else []}")
            for term in focuses.get(n, []):
                claims.append(
                    f"   Đối chiếu riêng thành phần «{term}»: câu trả lời có giữ đúng bao gồm/loại trừ "
                    f"và phạm vi ngoặc của nguồn không? Nếu sai, đánh unsupported_claims cho ID {n}."
                )
        cards = statement_evidence_cards(answer)
        applications = bindings.get("claim_applications")
        if support_version == "v18" and applications:
            for card in cards:
                if card.get("surface") == "claims" and 1 <= card.get("item_id", 0) <= len(applications):
                    card["application"] = applications[card["item_id"] - 1]
        system, user = render_prompt(
            "citation_support",
            support_version,
            question=state["question"],
            answer=answer.get("answer", ""),
            claims="\n".join(claims),
            company_context=format_request_company(state),
            history=format_history(state.get("history", []), settings.history_max_turns),
            on_date=(state.get("on_date") or date.today()).isoformat(),
            passages=passages or "(không có)",
            caveats=caveats or "(không có)",
            evidence_bindings=json.dumps(bindings, ensure_ascii=False),
            indexed_citations=json.dumps(answer.get("citations", []), ensure_ascii=False),
            evidence_cards=json.dumps(cards, ensure_ascii=False),
            all_passages=format_context([{
                **c, "content": "\n".join(f"[Q{i}] {quote}" for i, quote in enumerate(
                    c.get("quote_choices", source_quote_blocks(c["content"])), 1))}
                for c in context]) if support_version in {"v16", "v17", "v18"} else format_context(context),
            policy_passages=format_context([c for c in context if c.get("context_role") == "policy"]) or "(không có)",
            answer_requirements=format_requirements(state.get("answer_requirements", [])),
            request_contract=request_contract(state.get("request_types")),
            request_review_criteria="\n".join(f"- {item}" for item in review_criteria(state.get("request_types"))),
        )
        schema = ExplanationSupportResult if versions.support == "v9" else SupportResult
        if support_version in {"v11", "v12", "v13"}:
            schema = support_schema(len(split_claims(answer.get("answer", ""))))
        elif support_version in {"v14", "v15", "v16", "v17", "v18"}:
            factory = (unit_support_schema if support_version in {"v15", "v16", "v17", "v18"}
                       else statement_support_schema)
            schema = factory(tuple(tuple(refs) for refs in bindings.get("claims", [])),
                                              tuple(tuple(refs) for refs in bindings.get("caveats", [])),
                                              tuple(c["label"] for c in context),
                                              **({"part_flags": True} if support_version == "v18" else {}))
            if factory is unit_support_schema:
                # The field description saying so is stripped from the compact wire schema; live 29/10 every
                # supported verdict still carried a ~120-char reason, the largest text in the checker output.
                system += "\nreason chỉ ghi khi supported=false (một câu ngắn); supported=true thì reason=\"\"."
                if support_version == "v18":
                    # Descriptions are stripped from the compact wire schema, so the flags are defined here.
                    system += ("\nVới mỗi claim_evidence: depends_on_unknown=true nếu ý dựa vào dữ kiện của một "
                               "condition unknown trong case_checks (quy tắc chung/công thức/kết luận từ dữ kiện "
                               "đã biết là false; ý nêu một nhánh đúng như điều kiện của nguồn, dạng 'Nếu/Trường "
                               "hợp X thì Y', mà không nói tình huống thuộc nhánh đó cũng là false). "
                               "application_valid chỉ cho ý có APPLICATION trong evidence_cards: "
                               "true khi tình huống đủ mọi dấu hiệu của quy định, không bị ngoại lệ trong nguồn "
                               "loại ra, đúng sắc thuế và đối tượng; false nếu không; null nếu ý không có application.")
        if support_version in {"v14", "v15", "v16", "v17", "v18"} and state.get("conversation_resolution"):
            schema = coverage_schema(schema, state["question"], context,
                                     len(split_claims(answer.get("answer", ""))),
                                     tuple(state.get("request_parts", [])),
                                     tuple((u["unit_id"], u["request_quote"]) for u in state.get("request_units", [])))
            system += INSTRUCTIONS
            if state.get("request_parts"):
                system += "\nMỗi request_parts phải có đúng một request_checks, không gộp hoặc bỏ phần."
            if state.get("request_units"):
                system += ("\nMỗi unit_id có đúng một request_checks; chỉ ghi unit_id, backend tự điền "
                           "request_quote của unit đó. "
                           "Kiểm tra đúng chủ thể, sự kiện và điều kiện của nguồn: mở thêm khác chuyển địa chỉ; "
                           "địa điểm không tự là doanh nghiệp/đơn vị kế toán mới; không bỏ điều kiện "
                           "loại hóa đơn hoặc tiếp tục dùng hóa đơn cũ. Không kéo việc ngoài scope summary vào.")
        if support_version in {"v16", "v17", "v18"}:
            clarify = versions.answer in {"v18", "v19"}
            schema = with_case_checks(schema, {**state, "context_chunks": context}, clarify=clarify)
            case_text = (CASE_INSTRUCTIONS.replace("CASE_UNITS", "request_units trong ngữ cảnh")
                         if support_version in {"v17", "v18"} else CASE_INSTRUCTIONS)
            if support_version == "v18":
                case_text = per_part_case_instructions(case_text)
            system += "\n" + case_text + CASE_FIELD_GUIDE + (
                CHECK_CLARIFICATION_GUIDE if clarify else "")
            user += case_context(state, include_units=support_version not in {"v17", "v18"})
            if support_version == "v18" and state.get("case_plan"):
                system += CASE_PLAN_CHECK_RULE  # spec case-planning §6.1
                user += "\n" + format_case_plan(state["case_plan"])
        try:
            result = await gateway.structured_completion(
                "verify",
                system,
                user + conversation_context(state, compact=support_version in {"v17", "v18"}),
                schema,
                trace=trace,
                node_name="verify_citation_support",
                prompt_version=support_version,
            )
            if isinstance(result, (ProviderSupportResult, UnitProviderSupport)):
                if trace is not None:
                    for omission in result.omitted_conditions:
                        trace.record(
                            "support_omission", time.perf_counter(), prompt_version=support_version,
                            output_excerpt=json.dumps({
                                "attempt": state.get("retry_count", 0), "claim_id": omission.claim_id,
                                "label": omission.label, "quote": omission.quote[:140],
                                "reason": omission.reason[:180],
                            }, ensure_ascii=False),
                        )
                result = result.to_workflow_result()
            # Some checkers return a document/path in the label field. Bind
            # only an exact metadata match backed by the returned real quote;
            # ambiguous references still fail the existing contract below.
            for field in ("source_conflicts", "unresolved_conditions", "answer_part_checks"):
                if not hasattr(result, field):
                    continue
                items = []
                for item in getattr(result, field):
                    if item.label not in by_label and item.quote:
                        matches = [
                            c
                            for c in context
                            if item.label == f"{c['document_number']} — {c['structure_path']}"
                            and quote_in_source(item.quote, c["content"])
                        ]
                        if matches and len({normalize(c["content"]) for c in matches}) == 1:
                            item = item.model_copy(update={"label": matches[0]["label"]})
                    items.append(item)
                result = result.model_copy(update={field: items})
            return result
        except LLMError:
            return None

    def support_contract_error(state: TaxQAState, answer: dict[str, Any], result: SupportResult) -> str | None:
        expected = set(range(1, len(split_claims(answer.get("answer", ""))) + 1))
        if set(result.checked_claims) != expected or len(result.checked_claims) != len(expected):
            return "bộ kiểm tra chưa đánh giá đủ từng nhận định hoặc trả ID trùng"
        if (
            versions.support in {"v14", "v15", "v16", "v17", "v18"}
            and state.get("source_type") != "user_guide"
            and state.get("intent") != "system_action"
        ):
            bindings = answer.get("evidence_bindings") or {}
            for surface, verdicts, texts in (
                ("claims", result.claim_evidence, split_claims(answer.get("answer", ""))),
                ("caveats", result.caveat_evidence, answer.get("caveats", [])),
            ):
                assigned = bindings.get(surface, [])
                ids = sorted(v["item_id"] for v in verdicts)
                if len(assigned) != len(texts) or ids != list(range(1, len(texts) + 1)):
                    return "bộ kiểm tra thiếu verdict hoặc liên kết nguồn cho từng ý"
                for verdict in verdicts:
                    item_id = verdict["item_id"]
                    refs = verdict["citation_indices"]
                    if len(refs) != len(set(refs)) or any(i not in assigned[item_id - 1] for i in refs):
                        return "verdict viện dẫn nguồn không thuộc nhận định"
                    if verdict["supported"] and not refs:
                        return "verdict đạt thiếu nguồn hỗ trợ"
                    failed = result.unsupported_claims if surface == "claims" else result.unsupported_caveats
                    if verdict["supported"] == (item_id in failed):
                        return "verdict mâu thuẫn danh sách nhận định không được hỗ trợ"
        if not set(result.unsupported_claims) <= expected:
            return "bộ kiểm tra trả ID nhận định không tồn tại"
        known = {c["label"] for c in state.get("context_chunks", [])}
        if any(u.label not in known for u in result.unsupported):
            return "bộ kiểm tra trả nhãn nguồn không tồn tại"
        if any(not 1 <= n <= len(answer.get("caveats", [])) for n in result.unsupported_caveats):
            return "bộ kiểm tra trả ID lưu ý không tồn tại"
        by_label = {c["label"]: c["content"] for c in state.get("context_chunks", [])}
        if any(
            item.claim_id not in expected or item.label not in by_label
            or not quote_in_source(item.quote, by_label.get(item.label, ""))
            for item in getattr(result, "omission_checks", [])
        ):
            return "bộ kiểm tra trả điều kiện bỏ sót thiếu ID hoặc quote nguồn có thật"
        if versions.support == "v9":
            expected_parts = set(state.get("answer_requirements", []))
            requested_checks = [
                part for part in getattr(result, "answer_part_checks", []) if part.requirement in expected_parts
            ]
            checked_parts = [part.requirement for part in requested_checks]
            if set(checked_parts) != expected_parts or len(checked_parts) != len(expected_parts):
                return "bộ kiểm tra chưa đánh giá đủ từng ý cần giải thích hoặc trả ý trùng"
            if any(
                part.status == "missing"
                and (part.label not in by_label or not quote_in_source(part.quote, by_label.get(part.label, "")))
                for part in requested_checks
            ):
                return "ý đề nghị bổ sung chưa có nhãn và quote nguồn có thật"
        if any(
            c.claim_id not in expected
            or c.label not in by_label
            or not quote_in_source(c.quote, by_label.get(c.label, ""))
            for c in result.source_conflicts
        ):
            return "bộ kiểm tra trả mâu thuẫn thiếu ID hoặc trích dẫn nguồn có thật"
        if any(
            c.claim_id not in expected
            or c.label not in by_label
            or not quote_in_source(c.quote, by_label.get(c.label, ""))
            or len({normalize(branch) for branch in c.branches if branch.strip()}) < 2
            for c in result.unresolved_conditions
        ):
            return "bộ kiểm tra trả điều kiện chưa rõ thiếu ID, quote nguồn hoặc hai nhánh khác nhau"
        return None

    def clarification_from_conditions(result: SupportResult) -> dict[str, Any] | None:
        fields = {c.missing_field for c in result.unresolved_conditions}
        if len(fields) != 1:
            return None
        # Only the enum reaches the response. The checker's branches/wording are
        # diagnostic data, never a second, unverified legal answer.
        return {
            "answer": "",
            "citations": [],
            "caveats": [],
            "confidence": INSUFFICIENT_CONFIDENCE_CAP,
            "needs_clarification": True,
            "missing_field": next(iter(fields)),
            "insufficient_context": False,
        }

    def needs_support_check(answer: dict[str, Any]) -> bool:
        return bool(
            (settings.verify_citation_support or versions.support in {"v14", "v15", "v16", "v17", "v18"})
            and not answer.get("insufficient_context")
            and not answer.get("needs_clarification")
            and (answer.get("citations") or answer.get("caveats"))
        )

    def verified_omissions(result: SupportResult, state: TaxQAState, answer: dict[str, Any]) -> list[str]:
        """Validate omissions against all context, including uncited amendments."""
        passages = [c["content"] for c in state.get("context_chunks", [])]
        said = normalize(str(answer.get("answer", "")))
        kept: list[str] = []
        for text in result.omitted_exceptions[:3]:
            if any(quote_in_source(text, passage) for passage in passages) and normalize(text) not in said:
                kept.append(text.strip())
        return kept

    def completeness_report(result: SupportResult, state: TaxQAState) -> dict[str, Any]:
        if versions.support != "v9":
            return {}
        expected_parts = set(state.get("answer_requirements", []))
        checks = [part for part in getattr(result, "answer_part_checks", []) if part.requirement in expected_parts]
        return {
            "completeness_checked": True,
            "missing_answer_parts": [p.requirement for p in checks if p.status == "missing"],
            "unavailable_answer_parts": [p.requirement for p in checks if p.status == "source_missing"],
            "ignored_extra_answer_parts": sorted(
                {
                    p.requirement
                    for p in getattr(result, "answer_part_checks", [])
                    if p.requirement not in expected_parts
                }
            ),
        }

    async def verify_support(state: TaxQAState) -> dict[str, Any]:
        """Quotes are real text of their passages; now check the passages actually back the claims and the caveats."""
        answer = state.get("answer") or {}
        if not needs_support_check(answer):
            return {"validation_error": None}
        report = dict(state.get("citation_check") or {})
        result = await check_support(state, answer)
        if result is None:
            # The checker itself failed (provider or its own schema), not the answer: re-run only the checker, as a
            # graph resumes at the failed node. Live 28/10 this regenerated a correct GPT-4.1 answer instead (35% of
            # the turn's cost) and the checker then failed the same way again.
            if trace is not None:
                trace.record("support_checker_retry", time.perf_counter(), output_excerpt=json.dumps(
                    {"attempt": state.get("retry_count", 0)}))
            result = await check_support(state, answer)
        if result is None:
            if versions.support in {"v14", "v15", "v16", "v17", "v18"} and state.get("source_type") != "user_guide":
                report.update(support_checked=False, support_error=True)
                return {
                    # Twice unable to check: regenerating the answer would not help the checker; end safely.
                    "support_checker_failed": True,
                    "validation_error": "chưa kiểm chứng được từng nhận định và căn cứ",
                    "failed_claims": list(range(1, len(split_claims(answer.get("answer", ""))) + 1)),
                    "conditional_retry_pending": (state.get("conditional_retry_pending", False)
                                                   if versions.support in {"v15", "v16", "v17", "v18"} else True),
                    "support_check_pending": versions.support in {"v15", "v16", "v17", "v18"},
                    "citation_check": report,
                }
            if state.get("conditional_retry_pending"):
                report.update(support_checked=False, support_error=True)
                return {
                    "validation_error": "chưa kiểm chứng được việc xử lý điều kiện đã phát hiện trước đó",
                    "failed_claims": list(range(1, len(split_claims(answer.get("answer", ""))) + 1)),
                    "citation_check": report,
                }
            # The quote check already ran, so the answer is not failed; but it must not look fully verified.
            report.update(support_checked=False, support_error=True)
            return {"validation_error": None, "support_unchecked": True, "citation_check": report}
        if error := support_contract_error(state, answer, result):
            report.update(support_checked=False, support_error=True, support_contract_error=error)
            return {
                "validation_error": error,
                "citation_check": report,
                "failed_claims": list(range(1, len(split_claims(answer.get("answer", ""))) + 1)),
                "support_check_pending": versions.support in {"v15", "v16", "v17", "v18"},
            }
        if (versions.support in {"v14", "v15", "v16", "v17", "v18"} and trace is not None
                and hasattr(result, "claim_evidence")):
            for surface, verdicts in (("claim", result.claim_evidence), ("caveat", result.caveat_evidence)):
                for verdict in verdicts:
                    trace.record(
                        "statement_support", time.perf_counter(), prompt_version=versions.support,
                        output_excerpt=json.dumps({"surface": surface, **verdict}, ensure_ascii=False),
                    )
        known = {c["label"] for c in state.get("context_chunks", [])}
        unsupported = [u for u in result.unsupported if u.label in known]
        caveats = answer.get("caveats", [])
        drop = {n for n in result.unsupported_caveats if 1 <= n <= len(caveats)}
        failed_claims = sorted(
            {
                *result.unsupported_claims,
                *(c.claim_id for c in result.source_conflicts),
                *(c.claim_id for c in result.unresolved_conditions),
            }
        )
        report.update(
            support_checked=True,
            support_failed=len(unsupported),
            caveats_removed=len(drop),
            claims_checked=len(result.checked_claims),
            claims_failed=len(failed_claims),
            source_conflicts=len(result.source_conflicts),
            unresolved_conditions=len(result.unresolved_conditions),
            **completeness_report(result, state),
        )
        update: dict[str, Any] = {"citation_check": report}
        if per_part(answer):
            answer = dict(answer)  # gate_case adds the follow-up question; the state's own dict stays as it was
        if guarded := gate_case(state, answer, result, report):
            return guarded
        if per_part(answer):
            update["answer"] = answer
            code_claims, code_caveats = code_drops(state, answer, result.case_checks)
            if code_claims or code_caveats:
                # Code-layer drops are pruned here, never retried; only the checker's own verdicts can retry.
                answer, result = pruned_by_code(answer, result, code_claims, code_caveats)
                update["answer"] = answer
                caveats = answer.get("caveats", [])
                drop = {n for n in result.unsupported_caveats if 1 <= n <= len(caveats)}
                failed_claims = sorted({*result.unsupported_claims, *(c.claim_id for c in result.source_conflicts),
                                        *(c.claim_id for c in result.unresolved_conditions)})
                report.update(caveats_removed=len(drop), claims_checked=len(result.checked_claims),
                              claims_failed=len(failed_claims), per_part_dropped_claims=sorted(code_claims),
                              per_part_dropped_caveats=sorted(code_caveats))
                if not split_claims(answer.get("answer", "")):
                    return {**update, "answer": asks_instead(answer) or without_basis(answer),
                            "validation_error": None, "failed_claims": [], "support_check_pending": False,
                            "conditional_retry_pending": False}
        if (versions.support in {"v15", "v16", "v17", "v18"} and state.get("source_type") != "user_guide"
                and state.get("intent") != "system_action"):
            update["support_certificate"] = certificate(answer, result, state.get("context_chunks", []))
            update["support_check_pending"] = False
        request_checks = getattr(result, "request_checks", [])
        if request_checks:
            report.update(coverage_report(request_checks))
            report["request_coverage_answer_sha256"] = answer_fingerprint(answer)
            missing_sources = [c["unit_id"] for c in request_checks
                               if c.get("unit_id") and c["status"] == "source_missing"]
            update["retrieval_repair_units"] = missing_sources
            if missing_sources and not state.get("retrieval_repair_count", 0) and state.get("retry_count", 0) < 1:
                update.update(validation_error="Còn thiếu nguồn cho các việc " + ", ".join(missing_sources)
                              + "; cần truy xuất bổ sung trước khi sửa đáp án.", failed_claims=failed_claims)
            if trace is not None:
                trace.record("request_coverage", time.perf_counter(),
                             output_excerpt=json.dumps(request_checks, ensure_ascii=False))
        if drop:
            kept_caveats = [text for n, text in enumerate(caveats, start=1) if n not in drop]
            cleaned = {**answer, "caveats": kept_caveats}
            if bindings := answer.get("evidence_bindings"):
                cleaned["evidence_bindings"] = {
                    **bindings, "caveats": [refs for n, refs in enumerate(bindings.get("caveats", []), 1)
                                           if n not in drop],
                    # A kept caveat must keep its own unit, or a later per-part check reads another unit's case.
                    **({"caveat_units": [u for n, u in enumerate(bindings["caveat_units"], 1) if n not in drop]}
                       if "caveat_units" in bindings else {}),
                }
            update.update(answer=cleaned, caveats_removed=True)
        claims_left = set(range(1, len(split_claims(answer.get("answer", ""))) + 1)) - set(result.unsupported_claims)
        # Per part, a condition-dependent claim is already among unsupported_claims and takes the unsupported path
        # below; the claims left still answer their parts, so they are neither failed nor regenerated.
        if result.unresolved_conditions and not (per_part(answer) and claims_left):
            if state.get("retry_count", 0) >= 1 and (clarified := clarification_from_conditions(result)):
                return {
                    **update,
                    "answer": clarified,
                    "validation_error": None,
                    "failed_claims": [],
                    "conditional_retry_pending": False,
                }
            detail = "; ".join(
                f"nhận định {c.claim_id}: thiếu {c.missing_field}, nguồn [{c.label}] «{c.quote}»"
                for c in result.unresolved_conditions
            )
            return {
                **update,
                "conditional_retry_pending": True,
                "validation_error": (
                    f"kết luận phụ thuộc dữ kiện chưa được xác nhận: {detail}. "
                    "Hỏi đúng missing_field hoặc nêu đủ nhánh ngay trong answer; không chọn nhánh cụ thể "
                    "rồi đẩy điều kiện làm đổi kết luận sang caveats."
                ),
                "failed_claims": list(range(1, len(split_claims(answer.get("answer", ""))) + 1)),
            }
        if not unsupported and not failed_claims:
            omitted = verified_omissions(result, state, answer)
            report.update(omitted_exceptions=len(omitted))
            if not omitted:
                missing_requests = [c for c in request_checks if c["status"] == "missing"]
                if missing_requests and state.get("retry_count", 0) < 1:
                    details = json.dumps(missing_requests, ensure_ascii=False)
                    return {**update, "validation_error":
                            f"Còn bỏ sót yêu cầu có nguồn hỗ trợ: {details}. Bổ sung với quote phù hợp; "
                            "giữ các phần đã đúng. Không bịa quy định để trả đủ.",
                            "failed_claims": [], "conditional_retry_pending": False}
                coverage = section_coverage(answer)
                report.update(coverage)
                if coverage.get("missing_sections") and state.get("retry_count", 0) < 1:
                    details = "; ".join(PART_LABELS[p] for p in coverage["missing_sections"])
                    return {
                        **update,
                        "validation_error": f"Phần trình bày còn thiếu: {details}. "
                        "Bổ sung khi có căn cứ trong nguồn; nếu chưa đủ nguồn thì giữ phần đó rỗng. "
                        "Không tự tạo quy định để điền đủ các phần.",
                        "failed_claims": [],
                        "conditional_retry_pending": False,
                    }
                missing_parts = [
                    p
                    for p in getattr(result, "answer_part_checks", [])
                    if p.status == "missing" and p.requirement in state.get("answer_requirements", [])
                ]
                if versions.support == "v9" and missing_parts and state.get("retry_count", 0) < 1:
                    details = " | ".join(f"{p.requirement}, [{p.label}]: «{p.quote[:300]}»" for p in missing_parts)
                    return {
                        **update,
                        "validation_error": (
                            f"Câu trả lời chưa giải thích đủ các ý có căn cứ: {details}. "
                            "Bổ sung ngắn gọn vào answer với nhãn và quote phù hợp; không bịa số liệu hoặc quy định."
                        ),
                        "failed_claims": [],
                        "conditional_retry_pending": False,
                    }
                if update.get("retrieval_repair_units") and update.get("validation_error"):
                    return {**update, "conditional_retry_pending": False}
                return {**update, "validation_error": None, "conditional_retry_pending": False}
            if state.get("retry_count", 0) < 1:  # one more try: the answer must state it or ask back
                shown = " | ".join(text[:200] for text in omitted)
                return {
                    **update,
                    "conditional_retry_pending": True,
                    "validation_error": (
                        f"câu trả lời bỏ sót điều kiện hoặc ngoại lệ có trong nguồn: {shown}. "
                        "Nếu câu hỏi và hồ sơ đã đủ dữ kiện để biết trường hợp nào áp dụng, hãy nêu điều kiện/ngoại lệ "
                        "đó và áp dụng vào tình huống của người dùng. Chỉ hỏi lại khi dữ kiện cần để chọn trường hợp "
                        "thật sự chưa có, và chọn đúng trường dữ kiện mà điều kiện/ngoại lệ đó dựa vào"
                    ),
                    "failed_claims": [],
                }
            # A warning cannot repair an answer whose conclusion still depends
            # on an omitted condition. Withhold it if the retry did not fix it.
            return {
                **update,
                "conditional_retry_pending": True,
                "validation_error": "điều kiện làm đổi kết luận vẫn chưa được xử lý sau khi thử lại",
                "failed_claims": list(range(1, len(split_claims(answer.get("answer", ""))) + 1)),
            }
        detail = "; ".join(f"{u.label} ({u.reason})" for u in unsupported)
        if not detail:
            detail = "; ".join(f"nhận định {v['item_id']}: {v.get('reason', 'chưa được hỗ trợ')}"
                               for v in getattr(result, "claim_evidence", []) if not v["supported"])
        if failed_claims:
            detail += f"; nhận định thiếu nguồn hoặc không được hỗ trợ: {failed_claims}"
        if result.source_conflicts:
            detail += "; nguồn mâu thuẫn: " + "; ".join(
                f"nhận định {c.claim_id}, [{c.label}] «{c.quote}» ({c.reason})" for c in result.source_conflicts
            )
        claims = split_claims(answer.get("answer", ""))
        if (failed_claims and state.get("request_units") and not state.get("retrieval_repair_count", 0)
                and state.get("retry_count", 0) < 1):
            # A claim the passages do not back may simply lack its passage (live 28/10: only the rate article was
            # retrieved, so "800 × 15%" had no formula to cite and a rewrite on the same context failed again).
            # Before the one retry, search once with the failed claims themselves; the retry then has the context.
            # Coverage is derived after failed claims are dropped, so their unit shows as "unverified".
            owners = [c["unit_id"] for c in request_checks if c.get("unit_id") and (
                c["status"] == "unverified" or set(c.get("claim_ids", [])) & set(failed_claims))]
            units = owners or ([state["request_units"][0]["unit_id"]] if len(state["request_units"]) == 1 else [])
            if units:
                update["retrieval_repair_units"] = list(dict.fromkeys([*update.get("retrieval_repair_units", []),
                                                                       *units]))
                update["retrieval_repair_claims"] = [LABEL_REF.sub("", claims[i - 1]).strip()[:300]
                                                     for i in failed_claims if 1 <= i <= len(claims)][:3]
        return {
            **update,
            "validation_error": f"đoạn được dẫn không hỗ trợ nhận định gắn nhãn: {detail}",
            "failed_labels": sorted({u.label for u in unsupported}),
            "failed_claims": failed_claims,
        }

    async def low_confidence(state: TaxQAState) -> dict[str, Any]:
        """Retry did not fix it: keep only claims whose citation was verified, else state that there is no basis."""
        if state.get("conditional_retry_pending") or state.get("support_check_pending"):
            # A failed retry cannot erase a previously detected condition by
            # trimming another bad claim, nor by skipping an unavailable check.
            current = state.get("answer") or {}
            return {"answer": asks_instead(current) or without_basis(current), "validation_error": None}
        answer = dict(state.get("answer") or {})
        context_labels = {c["label"] for c in state.get("context_chunks", [])}
        valid = (context_labels & {c["label"] for c in answer.get("citations", [])}) - set(
            state.get("failed_labels", [])
        )
        citations = [c for c in answer.get("citations", []) if c.get("label") in valid]
        report = dict(state.get("citation_check") or {})
        report["dropped"] = len(answer.get("citations", [])) - len(citations)
        kept: list[str] = []
        if not answer.get("needs_clarification"):
            kept = [
                claim
                for n, claim in enumerate(split_claims(str(answer.get("answer", ""))), 1)
                if n not in state.get("failed_claims", []) and (used := text_labels(claim)) and used <= valid
            ]
        system_caveats = [UNVERIFIED_CAVEAT]
        if kept:
            if answer.get("evidence_bindings"):
                retained_ids = [n for n, claim in enumerate(split_claims(answer.get("answer", "")), 1)
                                if n not in state.get("failed_claims", [])
                                and (labels := text_labels(claim)) and labels <= valid]
                caveat_ids = [n for n, text in enumerate(answer.get("caveats", []), 1) if text_labels(text) <= valid]
                answer = retain_statement_evidence(answer, retained_ids, caveat_ids)
            else:
                answer["answer"], answer["citations"] = " ".join(kept), citations
        elif asked := asks_instead(answer):
            return {"answer": asked, "validation_error": None, "citation_check": report,
                    "jev_verification_pending": False}
        else:
            answer = without_basis(answer)
        answer["system_caveats"] = system_caveats
        answer["confidence"] = min(float(answer.get("confidence", 0.0)), INSUFFICIENT_CONFIDENCE_CAP)
        answer["force_expert"] = True
        return {"answer": answer, "validation_error": None, "citation_check": report,
                "jev_verification_pending": False}

    async def verify_kept(state: TaxQAState) -> dict[str, Any]:
        """Recheck kept text, including personal applications the model checker may have missed."""
        current = state.get("answer") or {}
        if not current.get("insufficient_context") and not current.get("needs_clarification"):
            try:
                validate_evidence_bindings(current)
            except EvidenceBindingError as exc:
                return {"answer": without_basis(current), "citation_check": {
                    **(state.get("citation_check") or {}), "evidence_binding_error": str(exc)}}
            labels = text_labels(current.get("answer", "")) | set().union(
                *(text_labels(c) for c in current.get("caveats", []))
            )
            cited = {c.get("label") for c in current.get("citations", [])}
            if (
                labels - cited
                or not check_quotes(current.get("citations", []), state.get("context_chunks", [])).ok
                or evidence_scope_risks(current, state.get("context_chunks", []))
                or polarity_risks(current, state.get("context_chunks", []))
            ):
                return {"answer": without_basis(current)}
        if guarded := gate_application(state, state.get("answer") or {}, final=True):
            return guarded
        answer = dict(state.get("answer") or {})
        if not needs_support_check(answer):
            return {}
        report = dict(state.get("citation_check") or {})
        if versions.support in {"v15", "v16", "v17", "v18"} and (reused := reuse_certificate(
            state.get("support_certificate"), answer, state.get("context_chunks", [])
        )):
            if trace is not None:
                trace.record("support_certificate_reused", time.perf_counter(),
                             output_excerpt=json.dumps({"claims_checked": reused["claims_checked"]}))
            return {"citation_check": {**report, **reused}}
        result = await check_support(state, answer)
        if result is None or support_contract_error(state, answer, result):
            report.update(support_checked=False, support_error=True)
            return {
                "answer": {**without_basis(answer), "system_caveats": answer.get("system_caveats", [])},
                "citation_check": report,
            }
        if guarded := gate_case(state, answer, result, report, final=True):
            return guarded
        report.update(completeness_report(result, state))
        if checks := getattr(result, "request_checks", []):
            report.update(coverage_report(checks), request_coverage_answer_sha256=answer_fingerprint(answer))
        code_claims, code_caveats = code_drops(state, answer, getattr(result, "case_checks", []))
        claims_left = set(range(1, len(split_claims(answer.get("answer", ""))) + 1)) - {
            *result.unsupported_claims, *(c.claim_id for c in result.source_conflicts), *code_claims}
        # Per part, a condition-dependent claim is already among unsupported_claims and is pruned below; the
        # claims left still answer their parts, so they are not swapped for a bare question.
        if result.unresolved_conditions and not (per_part(answer) and claims_left):
            report.update(support_checked=True, unresolved_conditions=len(result.unresolved_conditions))
            return {
                "answer": clarification_from_conditions(result) or without_basis(answer),
                "citation_check": report,
            }
        if omitted := verified_omissions(result, state, answer):
            report.update(support_checked=True, omitted_exceptions=len(omitted))
            return {"answer": without_basis(answer), "citation_check": report}
        bad = {u.label for u in result.unsupported}
        bad_claims = {*result.unsupported_claims, *(c.claim_id for c in result.source_conflicts), *code_claims}
        caveats = answer.get("caveats", [])
        drop = {n for n in [*result.unsupported_caveats, *code_caveats] if 1 <= n <= len(caveats)}
        kept = [
            claim
            for n, claim in enumerate(split_claims(str(answer.get("answer", ""))), 1)
            if n not in bad_claims and not (text_labels(claim) & bad)
        ]
        report.update(
            support_checked=True,
            support_failed=len(bad),
            caveats_removed=len(drop),
            claims_checked=len(result.checked_claims),
            claims_failed=len(bad_claims),
            source_conflicts=len(result.source_conflicts),
        )
        if not kept:
            return {
                "answer": asks_instead(answer) or {**without_basis(answer),
                                                   "system_caveats": answer.get("system_caveats", [])},
                "citation_check": report,
            }
        if answer.get("evidence_bindings"):
            retained_ids = [n for n, claim in enumerate(split_claims(answer.get("answer", "")), 1)
                            if n not in bad_claims and not (text_labels(claim) & bad)]
            answer = retain_statement_evidence(answer, retained_ids,
                                               [n for n in range(1, len(caveats) + 1) if n not in drop])
        else:
            answer["answer"] = " ".join(kept)
            answer["caveats"] = [text for n, text in enumerate(caveats, start=1) if n not in drop]
            used = text_labels(answer["answer"]) | set().union(*(text_labels(c) for c in answer["caveats"]))
            answer["citations"] = [c for c in answer.get("citations", []) if c.get("label") in used]
        answer["system_caveats"] = [*answer.get("system_caveats", []), ONLY_VERIFIED_CAVEAT]
        return {"answer": answer, "caveats_removed": bool(drop), "citation_check": report}

    return {
        "validate_answer": validate_answer,
        "verify_support": verify_support,
        "low_confidence": low_confidence,
        "verify_kept": verify_kept,
    }
