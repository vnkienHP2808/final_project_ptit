"""Reuse verified unchanged items after pruning, never after edits or source changes."""

import hashlib
import json

from app.modules.tax_qa.domain.evidence import evidence_cards
from app.modules.tax_qa.workflows.request_coverage import answer_fingerprint, coverage_report


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def context_digest(context):
    return digest([{k: c.get(k) for k in ("label", "chunk_id", "content")} for c in context])


def card_digest(card):
    # Citation indices can change after pruning; text and exact source identities cannot.
    return digest({"surface": card["surface"], "text": card["text"],
                   "quotes": [{k: q.get(k) for k in ("label", "quote")} for q in card["selected_quotes"]]})


def certificate(answer, result, context):
    passed = {"claims": {v["item_id"] for v in result.claim_evidence if v["supported"]},
              "caveats": {v["item_id"] for v in result.caveat_evidence if v["supported"]}}
    return {"context_sha256": context_digest(context),
            "items": [{"surface": c["surface"], "original_id": c["item_id"], "sha256": card_digest(c)}
                      for c in evidence_cards(answer) if c["item_id"] in passed[c["surface"]]],
            "request_checks": result.request_checks,
            **({"case_checks": result.case_checks, "case_sha256": digest(answer["case_assessments"])}
               if "case_assessments" in answer else {})}


def remap_coverage(checks, old_to_new, answer):
    updated = []
    for check in checks:
        item = dict(check)
        if item["status"] == "answered":
            if not all(i in old_to_new for i in item["claim_ids"]):
                item.update(status="unverified", claim_ids=[], label="", quote="")
            else:
                item["claim_ids"] = [old_to_new[i] for i in item["claim_ids"]]
        updated.append(item)
    return {**coverage_report(updated), "request_coverage_answer_sha256": answer_fingerprint(answer)}


def reuse_certificate(saved, answer, context):
    if not saved or saved["context_sha256"] != context_digest(context):
        return None
    if "case_assessments" in answer and (saved.get("case_sha256") != digest(answer["case_assessments"])
            or not saved.get("case_checks")
            or any(c["status"] not in {"resolved", "not_required"} for c in saved["case_checks"])):
        return None
    known = {}
    for item in saved["items"]:
        known.setdefault((item["surface"], item["sha256"]), []).append(item["original_id"])
    mapping = {}
    cards = evidence_cards(answer)
    for card in cards:
        originals = known.get((card["surface"], card_digest(card)), [])
        if len(originals) != 1:
            return None
        original = originals[0]
        if card["surface"] == "claims":
            mapping[original] = card["item_id"]
    return {**remap_coverage(saved["request_checks"], mapping, answer),
            **({"case_checks": saved["case_checks"]} if saved.get("case_checks") else {}),
            "support_checked": True, "support_certificate_reused": True,
            "claims_checked": len(mapping), "claims_failed": 0}
