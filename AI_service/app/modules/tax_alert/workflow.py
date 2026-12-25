"""Luồng 2 (spec 2026-11-19-tax-alert-scan): scan ERP products for a declared VAT rate the law does not support.

Rule layer first (domain.rules, no model); the products it cannot decide go to the model in batches against the pinned
VAT rate passages; code checks every model verdict before it becomes an alert. Nothing here writes the ERP database:
an alert waits for the accountant, and Java applies the confirmed category."""

import asyncio
import json
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import ValidationError

from app.modules.tax_alert.application.ports import ScanDeps
from app.modules.tax_alert.domain.rules import (
    DECLARED_LIST_KINDS,
    LIST_CLAIMS,
    CheckedVerdict,
    ProductChecks,
    ProductClass,
    ProductClasses,
    RuleVerdict,
    alert_severity,
    check_class,
    declared_list,
    fingerprint,
    list_claim,
    matching_tax_category,
    rule_verdict,
    scan_summary,
)
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError
from app.shared.product_label import variant_label

PAGE = 100  # ERPDataTool.products limit
# A rule alert is certain. A model alert has no measured confidence (21/12: the fixed 0.8 shown on every one read as a
# real score), so none is stored and the page shows none.
RULE_CONFIDENCE = 1.0
EVALUATE_PROMPT, VERIFY_PROMPT = "v4", "v1"


def pending(rule_code: str | None = None) -> dict[str, object]:
    return {"verdict": "pending", "rule_code": rule_code, "severity": None, "suggested_rate": None,
            "suggested_treatment": None, "suggested_tax_category_id": None, "reasoning": None, "legal_basis": [],
            "job_id": None}


async def check_product(deps: ScanDeps, form: dict[str, object], on_date: date | None = None) -> dict[str, object]:
    """POST /ai/tax/check (spec 2026-11-19 §5): the rule layer only, while the product form is open. The rate,
    treatment and tax type come from the ERP tax category the form chose, not from the form. What the rules cannot
    decide stays "pending" for the scan: no model call on a form save."""
    if form.get("tax_category_id") is None:
        return pending("no_tax_category")
    categories = await deps.products.tax_categories()
    chosen = next((c for c in categories if c["id"] == form["tax_category_id"]), None)
    if chosen is None:
        return pending("unknown_tax_category")
    product = {"id": form.get("id"), "name": form.get("name"), "category_id": form.get("category_id"),
               "tax_category_id": chosen["id"], "rate": chosen.get("rate"), "treatment": chosen.get("treatment"),
               "tax_type": chosen.get("tax_type")}
    # A form being saved is a new version of the product, so no earlier answer of the accountant applies to it.
    verdict = rule_verdict(product, None, await deps.store.category_mappings(on_date or date.today()))
    if verdict.kind == "undecided":
        return pending()
    if verdict.kind == "ok":
        return {**pending(verdict.rule_code), "verdict": "ok"}
    severity = verdict.severity
    if severity is None:
        sold = product["id"] is not None and product["id"] in await deps.products.sold_product_ids(30)
        severity = alert_severity(product["treatment"], product["rate"], verdict.suggested_treatment,
                                  verdict.suggested_rate, sold)
    suggested_id = None
    if verdict.suggested_rate is not None and verdict.suggested_treatment is not None:
        suggested_id = matching_tax_category(categories, verdict.suggested_rate, verdict.suggested_treatment)
    return {"verdict": "mismatch", "rule_code": verdict.rule_code, "severity": severity,
            "suggested_rate": None if verdict.suggested_rate is None else float(verdict.suggested_rate),
            "suggested_treatment": verdict.suggested_treatment, "suggested_tax_category_id": suggested_id,
            "reasoning": verdict.reasoning,
            "legal_basis": [{"legal_document_id": str(verdict.legal_document_id)}] if verdict.legal_document_id else [],
            "job_id": None}


async def scope_products(deps: ScanDeps, scope: dict) -> list[dict]:
    """Every product of the scope, page by page (ERP read-only), capped by tax_alert_max_products."""
    wanted = {k: scope[k] for k in ("product_ids", "category_ids") if scope.get(k)}
    cap = deps.settings.tax_alert_max_products
    out: list[dict] = []
    after = 0
    while len(out) < cap:
        page = await deps.products.products({**wanted, "after_id": after, "limit": min(PAGE, cap - len(out))})
        out += page
        if len(page) < PAGE:
            break
        after = page[-1]["id"]
    return out


def product_line(product: dict) -> dict:
    # No declared rate: the model classifies from what the product is, code compares (prompt v3+).
    return {"product_id": product["id"], "name": product.get("name"), "description": product.get("description") or "",
            "label": variant_label(product.get("variants")), "category": product.get("category")}


def context_text(entries: list[dict]) -> str:
    blocks = []
    for e in entries:
        quotes = "\n".join(f"[Q{i}] {q}" for i, q in enumerate(e["quotes"], 1))
        blocks.append(f"[{e['label']}] {e['document_number']} — {e['structure_path']} ({e.get('document_title')})"
                      f"\n{quotes}")
    return "\n\n".join(blocks)


def model_finding(product: dict, checked: CheckedVerdict, reasoning: str, sources: list[dict], sold: set[int],
                  on_date: date) -> dict:
    by_label = {e["label"]: e for e in sources}
    basis = [{"label": label, "document_number": by_label[label]["document_number"],
              "structure_path": by_label[label]["structure_path"], "chunk_id": by_label[label].get("chunk_id"),
              "quote": quote} for label, quote in checked.quotes or []]
    main = basis[0]["document_number"] if basis else None
    return {"product": product, "source": "llm", "rule_code": None, "confidence": None,
            "severity": alert_severity(product.get("treatment"), product.get("rate"), checked.suggested_treatment,
                                       checked.suggested_rate, product["id"] in sold),
            "suggested_rate": checked.suggested_rate, "suggested_treatment": checked.suggested_treatment,
            "legal_basis": basis, "reasoning": reasoning, "on_date": on_date.isoformat(),
            "fingerprint": fingerprint(product, checked.suggested_rate, checked.suggested_treatment, main)}


def rule_finding(product: dict, verdict: RuleVerdict, sold: set[int], on_date: date) -> dict:
    severity = verdict.severity or alert_severity(product.get("treatment"), product.get("rate"),
                                                  verdict.suggested_treatment, verdict.suggested_rate,
                                                  product["id"] in sold)
    return {"product": product, "source": "rule", "rule_code": verdict.rule_code, "confidence": RULE_CONFIDENCE,
            "severity": severity, "suggested_rate": verdict.suggested_rate,
            "suggested_treatment": verdict.suggested_treatment, "legal_basis": [], "reasoning": verdict.reasoning,
            "on_date": on_date.isoformat(), "legal_document_id": verdict.legal_document_id,
            "fingerprint": fingerprint(product, verdict.suggested_rate, verdict.suggested_treatment,
                                       verdict.rule_code)}


async def evaluate_batch(deps: ScanDeps, batch: list[dict], sources: list[dict], on_date: date, trace=None) -> dict:
    # The system part (instructions and sources) is the same for every batch, so the provider caches it.
    system, user = render_prompt("tax_alert_evaluate", EVALUATE_PROMPT, on_date=on_date.isoformat(),
                                 context=context_text(sources),
                                 products=json.dumps([product_line(p) for p in batch], ensure_ascii=False))
    result = await deps.gateway.structured_completion("answer", system, user, ProductClasses, trace=trace,
                                                      node_name="tax_alert_evaluate", prompt_version=EVALUATE_PROMPT)
    return {c.product_id: c for c in result.classes}


class Reading:
    """One product sent to the second reading (prompt tax_alert_verify): the claim and the sentences it is read
    against. A model claim: the alert stands when they name the product. The declared list (declared=True): the
    model put a listed product at the standard rate; the alert stands only when they do not name it."""

    def __init__(self, product: dict, cls: ProductClass, checked: CheckedVerdict, claim: str, quotes: list[str],
                 declared: bool = False) -> None:
        self.product, self.cls, self.checked = product, cls, checked
        self.claim, self.quotes, self.declared = claim, quotes, declared


def declared_reading(product: dict, cls: ProductClass, checked: CheckedVerdict, sources: list[dict]
                     ) -> Reading | None:
    """23/12: noodles declared not subject to VAT were never raised, absence_only kept them unsure every scan."""
    group = declared_list(product)
    quotes = [q for e in sources if e.get("kind") == DECLARED_LIST_KINDS.get(group) for q in e["quotes"]]
    if group is None or not quotes:
        return None
    return Reading(product, cls, checked, f"Doanh nghiệp đang khai: {LIST_CLAIMS[group]}", quotes, declared=True)


async def verify_batch(deps: ScanDeps, batch: list[Reading], trace=None) -> dict:
    """A second, independent reading of the alerts that rest on a list of the law (21/12: school notebooks put in
    "sách các loại"): does the quoted sentence name this kind of goods? Code only checked that the quote exists."""
    items = [{**product_line(r.product), "claim": r.claim, "quotes": r.quotes} for r in batch]
    system, user = render_prompt("tax_alert_verify", VERIFY_PROMPT, items=json.dumps(items, ensure_ascii=False))
    result = await deps.gateway.structured_completion("verify", system, user, ProductChecks, trace=trace,
                                                      node_name="tax_alert_verify", prompt_version=VERIFY_PROMPT)
    return {c.product_id: c for c in result.checks}


async def run_scan(deps: ScanDeps, scope: dict, job_id: str | None = None, trace=None) -> dict[str, Any]:
    """The tax_scan job (§3.4). Returns the job result; a failed batch is reported, the others still count."""
    on_date = date.fromisoformat(scope["on_date"]) if scope.get("on_date") else date.today()
    products = await scope_products(deps, scope)
    ids = [p["id"] for p in products]
    feedback = await deps.store.latest_feedback(ids) if ids else {}
    mappings = await deps.store.category_mappings(on_date)
    sold = await deps.products.sold_product_ids(30) if ids else set()
    findings, undecided, rule_ok = [], [], 0
    for product in products:
        verdict = rule_verdict(product, feedback.get(product["id"]), mappings)
        if verdict.kind == "ok":
            rule_ok += 1
        elif verdict.kind == "alert":
            findings.append(rule_finding(product, verdict, sold, on_date))
        else:
            undecided.append(product)
    errors, unsure, model_ok, to_verify = [], [], 0, []
    if undecided:
        sources = await deps.sources.vat_rate_sources(on_date)
        quotes = {e["label"]: e["quotes"] for e in sources}
        reduction_active = any(e.get("kind") == "reduction" for e in sources)
        size = deps.settings.tax_alert_batch_size
        for start in range(0, len(undecided), size):
            batch = undecided[start:start + size]
            try:
                verdicts = await asyncio.wait_for(evaluate_batch(deps, batch, sources, on_date, trace),
                                                  timeout=deps.settings.tax_alert_batch_seconds)
            except (LLMError, ValidationError, TimeoutError) as exc:
                errors.append({"code": "batch_failed", "error": type(exc).__name__,
                               "product_ids": [p["id"] for p in batch]})
                continue
            for product in batch:
                verdict = verdicts.get(product["id"])
                if verdict is None:
                    errors.append({"code": "verdict_missing", "product_ids": [product["id"]]})
                    continue
                checked = check_class(verdict, product, quotes, reduction_active)
                if checked.reason == "absence_only":
                    declared = check_class(verdict, product, quotes, reduction_active, declared_checked=True)
                    reading = declared_reading(product, verdict, declared, sources) \
                        if declared.verdict == "mismatch" else None
                    if reading is not None:
                        to_verify.append(reading)
                        continue
                if checked.verdict == "mismatch" and list_claim(verdict):
                    to_verify.append(Reading(product, verdict, checked, list_claim(verdict),
                                             [quote for _, quote in checked.quotes or []]))
                elif checked.verdict == "mismatch":
                    findings.append(model_finding(product, checked, verdict.reasoning, sources, sold, on_date))
                elif checked.verdict == "unsure":
                    unsure.append({"product_id": product["id"], "reason": checked.reason or "model_unsure",
                                   "reasoning": verdict.reasoning})
                else:
                    model_ok += 1
        for start in range(0, len(to_verify), size):
            batch = to_verify[start:start + size]
            try:
                checks = await asyncio.wait_for(verify_batch(deps, batch, trace),
                                                timeout=deps.settings.tax_alert_batch_seconds)
            except (LLMError, ValidationError, TimeoutError) as exc:
                # Not decided: an open alert of these products stays open, none is raised unchecked.
                errors.append({"code": "verify_failed", "error": type(exc).__name__,
                               "product_ids": [r.product["id"] for r in batch]})
                continue
            for r in batch:
                check = checks.get(r.product["id"])
                if check is None:
                    errors.append({"code": "verify_missing", "product_ids": [r.product["id"]]})
                elif check.names_product == ("no" if r.declared else "yes"):
                    findings.append(model_finding(r.product, r.checked, r.cls.reasoning, sources, sold, on_date))
                elif r.declared and check.names_product == "yes":
                    model_ok += 1  # the declared list names the product: the business is right, the model was not
                else:
                    unsure.append({"product_id": r.product["id"],
                                   "reason": f"{'declared' if r.declared else 'basis'}_{check.names_product}",
                                   "reasoning": check.reason})
    failed = {i for e in errors for i in e["product_ids"]}
    saved = await deps.store.save_scan(job_id, [i for i in ids if i not in failed], findings)
    alerts = [{"severity": f["severity"], "category": f["product"].get("category")} for f in findings]
    return {"scanned": len(products), "rule_ok": rule_ok, "model_evaluated": len(undecided), "model_ok": model_ok,
            "model_verified": len(to_verify),
            **saved, "unsure": unsure, "errors": errors, "on_date": on_date.isoformat(),
            "summary": scan_summary(len(products), alerts, len(unsure))}


class FeedbackRefused(ValueError):
    """The answer cannot be applied as asked (code for the API: no_suggestion, no_matching_tax_category)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


async def answer_alert(deps: ScanDeps, alert_id: str, action: str, chosen_tax_category_id: int | None,
                       reason: str | None, user_id: int | None) -> dict:
    """§3.5: the accountant's answer. AI records it and says what Java applies to the ERP; it never writes the ERP.
    confirm applies the ERP VAT category matching the suggestion; override applies the category chosen."""
    alert = await deps.store.get_alert(alert_id)
    apply_id = None
    if action == "confirm":
        if alert["suggested_rate"] is None or alert["suggested_treatment"] is None:
            raise FeedbackRefused("no_suggestion", "Cảnh báo không có mức đề xuất: chọn mức thuế khác (override).")
        apply_id = matching_tax_category(await deps.products.tax_categories(), Decimal(str(alert["suggested_rate"])),
                                         alert["suggested_treatment"])
        if apply_id is None:
            raise FeedbackRefused("no_matching_tax_category",
                                  "ERP chưa có loại thuế khớp mức đề xuất: tạo loại thuế hoặc chọn mức khác.")
    elif action == "override":
        apply_id = chosen_tax_category_id
    resolved = await deps.store.resolve(alert_id, action, chosen_tax_category_id, reason, user_id,
                                        apply_id if action == "confirm" else None)
    return {"alert_id": alert_id, "status": resolved["status"],
            "apply": {"product_id": alert["product_id"], "tax_category_id": apply_id} if apply_id else None}
