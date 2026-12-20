"""JEV decisions with a fake provider and the real SDK question/response types."""

import asyncio
import json
from dataclasses import replace
from datetime import date

import pytest

from app.config import Settings
from app.infrastructure.llm.typesafe import TypeSafeDecisionClient
from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.shared.errors import JevUnavailableError
from app.shared.tracing import TraceContext
from tests.unit.test_holdout_runner import prepared as prepared
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


class FakeDecisions:
    def __init__(self, *, scope=0.99, missing=False, bad_claims=(), scores=None, fail=None, intent="tax_question",
                 confidence=0.9):
        self.scope, self.missing, self.bad_claims, self.scores = scope, missing, bad_claims, scores
        self.fail = fail
        self.intent, self.confidence = intent, confidence
        self.calls = []

    async def ask(self, state, questions, trace, node_name):
        self.calls.append((state, questions, node_name))
        if self.fail:
            raise self.fail
        if node_name == "jev_route_and_guard":
            return {
                "scope": {"noul": self.scope},
                "needs": {"noul": 0.99 if self.missing else 0.01},
                "intent": {"choice": self.intent, "confidence": self.confidence},
                "tax": {"choice": "VAT", "confidence": 0.9},
                "field": {"choice": "purpose" if self.missing else "none", "confidence": 0.9},
                "evidence": {"choice": "C1" if self.missing and state["contexts"] else "none", "confidence": 0.9},
            }
        if node_name == "jev_rerank_chunks":
            return {key: {"score": (self.scores or {}).get(key, 2.5)} for key in questions}
        return {key: {"noul": 0.2 if int(key.split("_")[1]) in self.bad_claims else 0.9} for key in questions}


def configured(gateway=None, provider=None, retrieval=None):
    base = deps(gateway or base_gateway(), retrieval or FakeRetrieval([retrieved("a", 0.8)]))
    settings = base.settings.model_copy(update={"enable_jev": True})
    return replace(base, settings=settings, jev=JevGuard(provider or FakeDecisions(), settings))


def context_state():
    return {
        "question": "Khấu trừ tài sản?",
        "on_date": date(2031, 1, 1),
        "context_chunks": [
            {
                "label": "C1",
                "document_number": "SYNTHETIC",
                "structure_path": "Điều 1",
                "content": "Điều kiện tổng hợp.",
            }
        ],
    }


async def test_disabled_mode_never_calls_jev_and_keeps_the_baseline_result():
    provider = FakeDecisions(fail=AssertionError("JEV must not be called"))
    dependencies = configured(provider=provider)
    result = await run_tax_qa(request(), dependencies, use_jev=False)
    assert result["status"] == "answered" and provider.calls == []
    assert any(c["task"] == "intent" for c in dependencies.gateway.calls)


async def test_enabled_mode_uses_all_three_guard_functions():
    provider = FakeDecisions()
    dependencies = configured(provider=provider)
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "answered" and result["citation_check"]["jev_checked"] is True
    assert {c[2] for c in provider.calls} == {
        "jev_route_and_guard",
        "jev_rerank_chunks",
        "jev_verify_citations",
    }
    assert not any(c["task"] == "intent" for c in dependencies.gateway.calls)
    assert any(c["task"] == "verify" for c in dependencies.gateway.calls)  # existing semantic checks are retained


async def test_jev_relevant_passage_is_not_vetoed_by_low_cosine():
    # Regression for supermarket question23: a relevant accounting passage was
    # reranked successfully but blocked by the baseline-only cosine threshold.
    dependencies = configured(retrieval=FakeRetrieval([retrieved("inventory", 0.2)]))
    trace = TraceContext()
    result = await run_tax_qa(request(), dependencies, trace)
    assert result["status"] == "answered"
    check = next(e for e in trace.events if e.node_name == "retrieval_relevance")
    assert json.loads(check.output_excerpt) == {
        "method": "jev",
        "threshold": 1.2,
        "best_score": 2.5,
        "candidate_count": 1,
        "valid_score_count": 1,
        "passed": True,
    }


async def test_jev_rejected_passage_cannot_pass_on_high_cosine():
    dependencies = configured(
        provider=FakeDecisions(scores={"chunk_0": 1.19}),
        retrieval=FakeRetrieval([retrieved("irrelevant", 0.95)]),
    )
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "insufficient_evidence" and not result["citations"]
    assert not any(c["task"] == "answer" for c in dependencies.gateway.calls)


async def test_low_scope_ends_before_retrieval_and_generation():
    retrieval = FakeRetrieval([retrieved("a", 0.8)])
    dependencies = configured(provider=FakeDecisions(scope=0.1), retrieval=retrieval)
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "out_of_scope" and retrieval.search_calls == []
    assert not any(c["task"] == "answer" for c in dependencies.gateway.calls)


async def test_sure_dialogue_is_left_to_the_conversation_step_whatever_the_scope_score():
    async def route(**decisions):
        guard = JevGuard(FakeDecisions(**decisions), Settings(_env_file=None))
        return (await guard.jev_route_and_guard(context_state()))["intent"]

    assert await route(scope=0.4, intent="conversation") == "conversation"
    assert await route(scope=0.4, intent="conversation", confidence=0.6) == "out_of_scope"
    assert await route(scope=0.4, intent="tax_question") == "out_of_scope"
    assert await route(scope=0.4, intent="out_of_scope") == "out_of_scope"


async def test_source_backed_missing_field_is_asked_using_system_text():
    dependencies = configured(provider=FakeDecisions(missing=True))
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "needs_clarification"
    assert "mục đích" in result["clarification"] and result["citations"] == []
    assert not any(c["task"] == "answer" for c in dependencies.gateway.calls)


async def test_initial_missing_prediction_cannot_ask_without_retrieved_evidence():
    guard = JevGuard(FakeDecisions(missing=True), Settings(_env_file=None))
    result = await guard.jev_route_and_guard({"question": "Khấu trừ?"})
    assert result["needs_clarification"] is False


async def test_reranking_is_one_batched_request_filters_and_preserves_cosine():
    provider = FakeDecisions(scores={"chunk_0": 1.19, "chunk_1": 3.0, "chunk_2": 1.2})
    guard = JevGuard(provider, Settings(_env_file=None))
    candidates = [retrieved(str(i), 0.61 + i / 100) for i in range(20)]
    ranked = await guard.jev_rerank_chunks("query", candidates, 2)
    assert [c.chunk_id for c in ranked] == ["1", "3"]  # other 2.5 scores precede the 1.2 boundary
    assert ranked[0].score == candidates[1].score and ranked[0].rerank_score == 3
    assert len(provider.calls) == 1 and len(provider.calls[0][1]) == 20
    assert all(q["type"] == "score" and len(q["criteria"]) == 4 for q in provider.calls[0][1].values())


async def test_rerank_empty_pool_does_not_call_provider():
    provider = FakeDecisions()
    assert await JevGuard(provider, Settings(_env_file=None)).jev_rerank_chunks("q", []) == []
    assert provider.calls == []


async def test_wider_pool_ranks_candidate_thirty_before_selecting_final_context():
    provider = FakeDecisions(scores={"chunk_29": 3.0})
    guard = JevGuard(provider, Settings(_env_file=None))
    candidates = [retrieved(str(i), 0.7) for i in range(35)]
    ranked = await guard.jev_rerank_chunks("query", candidates, 1)
    assert [c.chunk_id for c in ranked] == ["29"]
    assert len(provider.calls[0][1]) == 30


@pytest.mark.parametrize("score,failed", [(0.22, {1}), (0.449, {1}), (0.45, set()), (0.47, set())])
async def test_claim_support_uses_its_own_threshold_with_an_inclusive_boundary(score, failed):
    class ClaimDecisions(FakeDecisions):
        async def ask(self, state, questions, trace, node_name):
            return {key: {"noul": score} for key in questions}

    settings = Settings(_env_file=None, jev_noul_threshold=0.9, jev_claim_noul_threshold=0.45)
    guard = JevGuard(ClaimDecisions(), settings)
    assert await guard.jev_verify_citations(context_state(), {"answer": "Một nhận định [C1]."}) == failed


async def test_relaxed_claim_threshold_does_not_relax_scope_routing():
    settings = Settings(_env_file=None, jev_noul_threshold=0.5, jev_claim_noul_threshold=0.45)
    guard = JevGuard(FakeDecisions(scope=0.47), settings)
    assert (await guard.jev_route_and_guard(context_state()))["intent"] == "out_of_scope"


async def test_citation_only_tail_is_attached_to_the_claim_instead_of_verified_as_another_claim():
    provider = FakeDecisions()
    guard = JevGuard(provider, Settings(_env_file=None))
    answer = {"answer": "Ghi nhận doanh thu nếu dịch vụ đã hoàn thành. [C1][C2]"}
    assert await guard.jev_verify_citations(context_state(), answer) == set()
    questions = provider.calls[0][1]
    assert len(questions) == 1
    assert questions["claim_1"]["instructions"]["claim"] == answer["answer"]


async def test_claim_verification_receives_only_its_assigned_direct_quotes():
    provider = FakeDecisions()
    guard = JevGuard(provider, Settings(_env_file=None))
    answer = {"answer": "Nhận định thứ nhất. [C1]\n\nNhận định thứ hai. [C1]", "caveats": [],
              "citations": [{"label": "C1", "quote": "Bằng chứng thứ nhất."},
                            {"label": "C1", "quote": "Bằng chứng thứ hai."}],
              "evidence_bindings": {"claims": [[1], [2]], "caveats": []}}
    await guard.jev_verify_citations(context_state(), answer)
    payload = provider.calls[0][0]
    assert [c["selected_quotes"][0]["quote"] for c in payload["evidence_cards"]] == [
        "Bằng chứng thứ nhất.", "Bằng chứng thứ hai."]
    assert "another claim's quote" in provider.calls[0][1]["claim_1"]["instructions"]["question"]


def test_citation_tail_merging_preserves_a_real_following_claim_and_unattached_labels():
    from app.modules.tax_qa.domain.citations import split_claims

    assert split_claims("Điều kiện thứ nhất.\n[C1]\nĐiều kiện thứ hai [C2].") == [
        "Điều kiện thứ nhất. [C1]",
        "Điều kiện thứ hai [C2].",
    ]
    assert split_claims("[C1]\nKết luận chưa có nguồn.") == ["[C1]", "Kết luận chưa có nguồn."]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 3.1, True, "2.5"])
async def test_invalid_rank_score_is_rejected(bad):
    guard = JevGuard(FakeDecisions(scores={"chunk_0": bad}), Settings(_env_file=None))
    with pytest.raises(JevUnavailableError):
        await guard.jev_rerank_chunks("q", [retrieved("a", 0.8)])


async def test_partial_provider_response_is_rejected():
    class Partial(FakeDecisions):
        async def ask(self, *args, **kwargs):
            return {}

    with pytest.raises(JevUnavailableError):
        await JevGuard(Partial(), Settings(_env_file=None)).jev_route_and_guard({"question": "q"})


async def test_rejected_claims_are_retried_then_withheld():
    dependencies = configured(provider=FakeDecisions(bad_claims={1}))
    # Canned responses are reusable, including the retry.
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "insufficient_evidence" and result["citations"] == []
    assert sum(c["task"] == "answer" for c in dependencies.gateway.calls) == 2
    assert result["needs_expert"] is True


async def test_jev_failure_cannot_silently_turn_into_a_baseline_run():
    dependencies = configured(provider=FakeDecisions(fail=JevUnavailableError("not available")))
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "error" and result["error_code"] == "jev_unavailable"
    assert dependencies.gateway.calls == []


async def test_enabling_without_an_adapter_fails_before_any_llm_call():
    dependencies = deps(base_gateway(), FakeRetrieval([]))
    result = await run_tax_qa(request(), dependencies, use_jev=True)
    assert result["error_code"] == "jev_unavailable" and dependencies.gateway.calls == []


async def test_provider_timeout_stops_the_enabled_run():
    class Slow(FakeDecisions):
        async def ask(self, *args, **kwargs):
            await asyncio.sleep(1)
            return {}

    dependencies = configured(provider=Slow())
    dependencies.settings.chat_deadline_seconds = 0.01
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "error" and result["error_code"] == "deadline_exceeded"


async def test_sdk_adapter_sends_real_primitives_and_estimates_pinned_prices():
    pytest.importorskip("typesafe_sdk")  # optional runtime extra; exercised in the JEV test environment
    from typesafe_sdk import Choice, Noul, Score, SystemOneResponse

    class SDKClient:
        async def system_one(self, **kwargs):
            assert isinstance(kwargs["questions"]["yes"], Noul)
            assert isinstance(kwargs["questions"]["pick"], Choice)
            assert isinstance(kwargs["questions"]["rank"], Score)
            return SystemOneResponse(
                model="jev-test",
                usage={"input_tokens": 12, "output_tokens": 0},
                answers={
                    "yes": {"type": "noul", "noul": 0.9},
                    "pick": {"type": "choice", "choice": "a", "confidence": 0.9, "probabilities": {"a": 0.9, "b": 0.1}},
                    "rank": {
                        "type": "score",
                        "score": 2.0,
                        "confidence": 0.9,
                        "legend": {0: "no", 1: "partial", 2: "yes"},
                        "probabilities": {0: 0.0, 1: 0.0, 2: 1.0},
                    },
                },
            )

    trace = TraceContext()
    result = await TypeSafeDecisionClient(Settings(_env_file=None), SDKClient()).ask(
        {},
        {
            "yes": {"type": "noul", "instructions": "yes?"},
            "pick": {"type": "choice", "criteria": {"a": "A", "b": "B"}},
            "rank": {"type": "score", "criteria": ["no", "partial", "yes"]},
        },
        trace,
        "jev_test",
    )
    assert result["yes"]["noul"] == 0.9
    assert trace.events[0].input_tokens == 12 and trace.events[0].cost_known is True
    assert trace.events[0].estimated_cost == pytest.approx(12 * 0.042 / 1_000_000)


async def test_missing_api_key_is_explicit_and_secret_config_is_not_serialized():
    settings = Settings(_env_file=None, openrouter_api_key="")
    with pytest.raises(JevUnavailableError, match="OPENROUTER_API_KEY"):
        await TypeSafeDecisionClient(settings).ask({}, {"q": {"type": "noul", "instructions": "q"}}, None, "test")
    settings.openrouter_api_key = "PRIVATE_VALUE"
    assert "PRIVATE_VALUE" not in str(settings) and "openrouter_api_key" not in settings.model_dump()


async def test_opt_in_ranked_context_is_captured_for_auditing():
    from tests.eval.run_holdout import CapturingRetrieval

    capture = CapturingRetrieval(FakeRetrieval([retrieved("a", 0.8), retrieved("b", 0.7)]))
    result = await run_tax_qa(request(), configured(retrieval=capture))
    assert result["status"] == "answered"
    assert len(capture.record["candidates"]) == 2 and capture.record["expanded"]
    assert all(c["rerank_score"] == 2.5 for c in capture.record["candidates"])


async def test_a_successful_retry_clears_jev_pending_verification():
    class CorrectOnRetry(FakeDecisions):
        async def ask(self, state, questions, trace, node_name):
            if node_name == "jev_verify_citations":
                self.bad_claims = {1} if not any(c[2] == node_name for c in self.calls) else set()
            return await super().ask(state, questions, trace, node_name)

    dependencies = configured(provider=CorrectOnRetry())
    result = await run_tax_qa(request(), dependencies)
    assert result["status"] == "answered" and result["citation_check"]["jev_claims_failed"] == 0
    assert sum(c["task"] == "answer" for c in dependencies.gateway.calls) == 2


@pytest.mark.parametrize("probability", [float("nan"), -0.1, 1.1, True, "0.9"])
async def test_scope_probability_must_be_a_finite_number(probability):
    with pytest.raises(JevUnavailableError):
        await JevGuard(FakeDecisions(scope=probability), Settings(_env_file=None)).jev_route_and_guard(
            {"question": "q"}
        )


async def test_sdk_timeout_does_not_suppress_unknown_billing():
    pytest.importorskip("typesafe_sdk")

    class SlowSDK:
        async def system_one(self, **kwargs):
            await asyncio.sleep(1)

    trace = TraceContext()
    settings = Settings(_env_file=None, jev_timeout_s=0.01)
    with pytest.raises(JevUnavailableError):
        await TypeSafeDecisionClient(settings, SlowSDK()).ask(
            {}, {"q": {"type": "noul", "instructions": "q"}}, trace, "jev_test"
        )
    assert len(trace.events) == 1 and trace.events[0].cost_known is False


@pytest.mark.parametrize("status", [401, 402, 429, 500])
async def test_sdk_failure_records_http_status_without_leaking_provider_body(status, caplog):
    import logging

    import httpx2
    from typesafe_sdk import TypeSafeAPIError

    secret = "PRIVATE_PROVIDER_BODY_AND_KEY"

    class FailedSDK:
        async def system_one(self, **kwargs):
            raise TypeSafeAPIError(
                status,
                {"error": {"message": secret}},
                httpx2.Headers({"authorization": f"Bearer {secret}"}),
            )

    trace = TraceContext()
    with caplog.at_level(logging.WARNING, logger="app.infrastructure.llm.typesafe"):
        with pytest.raises(JevUnavailableError):
            await TypeSafeDecisionClient(Settings(_env_file=None), FailedSDK()).ask(
                {}, {"q": {"type": "noul", "instructions": "q"}}, trace, "jev_test"
            )
    assert f"http_status={status}" in trace.events[0].output_excerpt
    assert f"http_status={status}" in caplog.text
    assert trace.trace_id in caplog.text
    assert secret not in caplog.text and secret not in str(trace.events)
    assert trace.events[0].cost_known is False


async def test_openrouter_sdk_uses_existing_key_exact_endpoint_pin_and_reported_cost(monkeypatch):
    pytest.importorskip("typesafe_sdk")
    import json

    import httpx2
    import typesafe_sdk

    real_client = typesafe_sdk.AsyncTypeSafeClient
    observed = []

    def respond(request):
        assert str(request.url) == "https://openrouter.ai/api/v1/systemone"
        assert request.headers["authorization"] == "Bearer PRIVATE_OPENROUTER_KEY"
        payload = json.loads(request.content)
        assert payload["model"] == "jev-1.14"
        observed.append(payload)
        return httpx2.Response(
            200,
            json={
                "model": "typesafe/jev-1.14-20261014",
                "usage": {"input_tokens": 700, "output_tokens": 9, "cost": 0.000123},
                "answers": {"scope": {"type": "noul", "noul": 0.9}},
            },
        )

    def factory(**kwargs):
        assert kwargs["api_key"] == "PRIVATE_OPENROUTER_KEY"
        assert kwargs["base_url"] == "https://openrouter.ai/api"
        assert kwargs["model"] == "jev-1.14"
        return real_client(**kwargs, transport=httpx2.MockTransport(respond))

    monkeypatch.setattr(typesafe_sdk, "AsyncTypeSafeClient", factory)
    trace = TraceContext()
    result = await TypeSafeDecisionClient(Settings(_env_file=None, openrouter_api_key="PRIVATE_OPENROUTER_KEY")).ask(
        {"text": "synthetic"}, {"scope": {"type": "noul", "instructions": "scope?"}}, trace, "jev_test"
    )
    assert len(observed) == 1 and result["scope"]["noul"] == 0.9
    assert trace.events[0].estimated_cost == 0.000123 and trace.events[0].cost_known
    assert trace.events[0].model_name == "typesafe/jev-1.14-20261014"
    assert "PRIVATE_OPENROUTER_KEY" not in str(trace.events)


def test_jev_model_is_pinned_and_provider_key_is_not_separate():
    from pydantic import ValidationError

    settings = Settings(_env_file=None)
    assert settings.jev_model == "jev-1.14" and settings.jev_base_url == "https://openrouter.ai/api"
    assert not hasattr(settings, "typesafe_api_key")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jev_model="jev-latest")


def test_ablation_manifest_binds_mode_and_hides_the_typesafe_key():
    from tests.eval.manifest import replay_manifest

    settings = Settings(_env_file=None, openrouter_api_key="PRIVATE_VALUE")
    baseline = replay_manifest([], ["v4"], "dev", None, settings)
    jev = replay_manifest([], ["v4"], "dev", None, settings.model_copy(update={"enable_jev": True}))
    assert baseline["sha256"] != jev["sha256"]
    assert jev["settings"]["enable_jev"] is True and "PRIVATE_VALUE" not in str(jev)


def test_unknown_provider_cost_is_not_reported_as_a_zero_total():
    from tests.eval.run_holdout import summary
    from tests.unit.test_holdout_gate import row

    result = summary(
        [
            {
                "question_id": "new_1",
                "latency_s": 1,
                "citations": [],
                "quotes_verbatim": 0,
                "n_citations": 0,
                "status": "error",
                "cost_usd": 0.01,
                "cost_incomplete": True,
            }
        ],
        [row(id="new_1")],
    )
    assert result["estimated_cost_usd"] is None and result["known_cost_component_usd"] == 0.01


async def test_paid_jev_run_without_a_key_is_rejected_before_claiming_holdout(prepared):
    # Fixture lives in test_holdout_runner, imported explicitly below.
    from tests.eval import run_holdout as runner
    from tests.eval.holdout_gate import build_lock

    args, _rows, provider = prepared
    args.mode, args.run = "jev", True
    settings = runner.get_settings().model_copy(update={"enable_jev": True})
    import json

    args.lock.write_text(json.dumps(build_lock(args.dataset, args.previous, settings)), encoding="utf-8")
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        await runner.execute(args)
    assert not args.output.exists() and not args.lock.with_suffix(args.lock.suffix + ".execution.json").exists()
    provider.assert_not_called()


@pytest.mark.parametrize("mode", ["baseline", "jev"])
def test_documented_run_eval_mode_dispatches_without_calling_http(monkeypatch, mode):
    import sys
    from unittest.mock import AsyncMock

    from tests.eval import compare_generators, run_eval

    compare = AsyncMock()
    monkeypatch.setattr(compare_generators, "main_async", compare)
    monkeypatch.setattr(sys, "argv", ["run_eval", "--mode", mode, "--tag", "synthetic_new"])
    run_eval.main()
    assert compare.await_args.args[-1] == mode
    assert compare.await_args.args[3] == "dev"


def test_documented_ablation_command_requires_an_explicit_output_tag(monkeypatch):
    import sys

    from tests.eval import run_eval

    monkeypatch.setattr(sys, "argv", ["run_eval", "--mode", "jev"])
    with pytest.raises(SystemExit):
        run_eval.main()


async def test_ablation_records_a_safe_jev_error_as_an_operational_failure(monkeypatch):
    from unittest.mock import AsyncMock

    from tests.eval import smoke_generators

    monkeypatch.setattr(smoke_generators, "get_settings", lambda: Settings(_env_file=None, openrouter_api_key="test"))
    monkeypatch.setattr(
        smoke_generators,
        "run_tax_qa",
        AsyncMock(
            return_value={
                "status": "error",
                "error_code": "jev_unavailable",
                "answer": "Lớp quyết định JEV chưa khả dụng.",
            }
        ),
    )
    result = await smoke_generators.run_one(
        "test/model",
        {
            "id": "synthetic",
            "query": "q",
            "as_of_date": "2031-01-01",
            "category": "single_clause",
        },
        FakeRetrieval([]),
        use_jev=True,
    )
    assert result.ok is False and result.evaluation_mode == "jev" and result.error == "jev_unavailable"


def test_direct_graph_construction_cannot_bypass_the_enabled_guard():
    from app.modules.tax_qa.workflows.graph import build_tax_qa_graph

    dependencies = deps(base_gateway(), FakeRetrieval([]))
    dependencies.settings = dependencies.settings.model_copy(update={"enable_jev": True})
    with pytest.raises(JevUnavailableError):
        build_tax_qa_graph(dependencies)


async def test_asking_the_assistant_to_change_the_tax_profile_is_not_software_navigation():
    # AGENT_ACTIONS_20261122 act_08: "Hồ sơ thuế đang ghi sai… Sửa loại hình giúp." came back system_action (0.51), so
    # the turn left the agent and its proposal tools. The label now says who does the change.
    provider = FakeDecisions()
    await run_tax_qa(request(), configured(provider=provider))
    route = next(c for c in provider.calls if c[2] == "jev_route_and_guard")
    intent = route[1]["intent"]
    assert "tax profile" in intent["criteria"]["system_action"] and "tax_question" in intent["instructions"]
    assert "update the company tax profile" in intent["instructions"]


async def test_the_route_guard_sees_the_attached_files_and_the_rule_that_they_are_in_scope():
    # live 01/12 CHAT_FILES_20261130 case 8: "Giá thuê nhà mỗi tháng và tiền đặt cọc là bao nhiêu?" with a rental
    # contract attached was routed out_of_scope: the guard saw the question alone, not the file it is about
    provider = FakeDecisions()
    guard = JevGuard(provider, Settings(_env_file=None, enable_jev=True))
    contract = {"label": "F1", "id": "f1", "name": "hop-dong[1].pdf", "kind": "text",
                "content": "HỢP ĐỒNG THUÊ NHÀ\nGiá thuê: 12.000.000 đồng/tháng.\n" + "x" * 3000}
    await guard.jev_route_and_guard({**context_state(), "attached_files": [contract]})
    sent, questions, _ = provider.calls[-1]
    files = sent["attached_documents"]
    assert files == [{"label": "F1", "name": "hop-dong(1).pdf", "beginning": files[0]["beginning"]}]
    assert "Giá thuê: 12.000.000 đồng/tháng." in files[0]["beginning"]
    assert len(files[0]["beginning"]) <= 1_600
    for key in ("scope", "intent"):
        assert "attached" in questions[key]["instructions"]


async def test_the_route_guard_input_is_unchanged_without_files():
    provider = FakeDecisions()
    guard = JevGuard(provider, Settings(_env_file=None, enable_jev=True))
    await guard.jev_route_and_guard(context_state())
    sent, questions, _ = provider.calls[-1]
    assert "attached_documents" not in sent and "attached" not in questions["scope"]["instructions"]
