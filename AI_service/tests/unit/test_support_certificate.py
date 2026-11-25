"""Evidence certificates survive pruning/remapping, never factual/source changes."""

from copy import deepcopy

import pytest

from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.workflows.nodes.jev import decorate
from app.modules.tax_qa.workflows.statement_answer import retain_statement_evidence
from app.modules.tax_qa.workflows.support_certificate import certificate, reuse_certificate
from app.modules.tax_qa.workflows.support_contract import GroundedSupportResult
from tests.unit.test_jev_guard import FakeDecisions
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps


def fixture():
    answer = {"answer": "First rule. [C1]\n\nSecond rule. [C1]", "caveats": [],
              "citations": [{"label": "C1", "quote": "First source sentence."},
                            {"label": "C1", "quote": "Second source sentence."}],
              "evidence_bindings": {"claims": [[1], [2]], "caveats": []}}
    context = [{"label": "C1", "chunk_id": "source", "content": "First source sentence. Second source sentence."}]
    result = GroundedSupportResult(checked_claims=[1, 2], unsupported_claims=[2], unsupported=[],
        unsupported_caveats=[], source_conflicts=[], unresolved_conditions=[], omitted_exceptions=[],
        claim_evidence=[{"item_id": 1, "supported": True, "citation_indices": [1]},
                        {"item_id": 2, "supported": False, "citation_indices": []}],
        request_checks=[{"unit_id": "U1", "request_quote": "first", "status": "answered", "claim_ids": [1],
                         "label": "", "quote": ""},
                        {"unit_id": "U2", "request_quote": "second", "status": "answered", "claim_ids": [2],
                         "label": "", "quote": ""}])
    return answer, context, certificate(answer, result, context)


def test_pruned_verified_item_reuses_proof_and_marks_removed_unit_unverified():
    answer, context, proof = fixture()
    kept = retain_statement_evidence(answer, [1], [])
    report = reuse_certificate(proof, kept, context)
    assert report["support_certificate_reused"] and report["claims_failed"] == 0
    assert report["request_checks"][0]["status"] == "answered"
    assert report["request_checks"][1]["status"] == "unverified"
    assert proof["request_checks"][1]["status"] == "answered"  # Source certificate is immutable.
    assert reuse_certificate(proof, answer, context) is None  # Unsupported item cannot be revived.


@pytest.mark.parametrize("mutation", ["text", "quote", "source", "unverified_item", "binding"])
def test_changed_or_unverified_items_cannot_reuse_support(mutation):
    answer, context, proof = fixture()
    kept = retain_statement_evidence(answer, [1], [])
    if mutation == "text":
        kept["answer"] = "Different claim. [C1]"
    elif mutation == "quote":
        kept["citations"][0]["quote"] = "Other source sentence."
    elif mutation == "source":
        context = [{**context[0], "content": "The source changed."}]
    elif mutation == "unverified_item":
        kept = retain_statement_evidence(answer, [2], [])
    else:
        kept["citations"].append({"label": "C1", "quote": "Second source sentence."})
        kept["evidence_bindings"]["claims"] = [[2]]
    assert reuse_certificate(proof, kept, context) is None


def test_duplicate_text_proofs_do_not_guess_original_coverage_ids():
    answer, context, proof = fixture()
    proof["items"].append({**deepcopy(proof["items"][0]), "original_id": 3})
    assert reuse_certificate(proof, retain_statement_evidence(answer, [1], []), context) is None


async def test_final_jev_subset_keeps_only_passed_items_and_remaps_coverage_without_more_calls():
    answer, context, proof = fixture()
    d = deps(base_gateway(), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v15")
    provider = FakeDecisions(bad_claims=(2,))
    d.jev = JevGuard(provider, d.settings)
    async def checked(_state):
        return {}  # The checker proof has already been validated by the base node.
    nodes = decorate({"verify_support": checked, "verify_kept": checked}, d, None)
    current = {"question": "Review both rules", "history": [], "answer": answer,
               "context_chunks": context, "request_units": [{"unit_id": "U1"}, {"unit_id": "U2"}],
               "citation_check": {"support_checked": True, "claims_checked": 2,
                                  "request_checks": proof["request_checks"]}}
    result = await nodes["verify_kept"](current)
    assert result["answer"]["answer"] == "First rule. [C1]"
    assert result["citation_check"]["jev_original_claims_failed"] == 1
    assert result["citation_check"]["jev_claims_failed"] == 0
    assert result["citation_check"]["claims_checked"] == 1
    assert result["citation_check"]["request_checks"][1]["status"] == "unverified"
    assert len(provider.calls) == 1
