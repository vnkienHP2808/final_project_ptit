"""POST /ai/chat/stream: the turn's stages, then the /ai/chat body (plan 2026-11-13-chat-progress-stream)."""

import asyncio
import json
from types import SimpleNamespace

import httpx
from fastapi import FastAPI

from app.auth import Principal, require_internal_jwt
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import Settings, get_settings
from app.entrypoints.errors import install_error_handlers
from app.modules.tax_qa import api
from app.modules.tax_qa.workflows.graph import STAGES, reporting
from app.shared.errors import Conflict, ServiceUnavailable
from app.shared.progress import listening, report_delta, report_stage, report_step
from tests.conftest import FakeIdempotencyStore

REPLY = {"session_id": "s", "message_id": "00000000-0000-0000-0000-000000000001", "answer": "A",
         "confidence": 0.9, "needs_expert": False, "intent": "tax_question", "trace_id": "t"}


def stream_app(ask, *, enabled=True, store=None, heartbeat=10.0) -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(api.router)
    settings = Settings(_env_file=None, chat_stream_enabled=enabled, chat_stream_heartbeat_seconds=heartbeat)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[require_internal_jwt] = lambda: Principal("7")
    app.dependency_overrides[get_chat_service] = lambda: SimpleNamespace(ask=ask)
    app.dependency_overrides[get_idempotency_store] = lambda: store or FakeIdempotencyStore()
    return app


async def post(app: FastAPI, path="/ai/chat/stream", key="k1") -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.post(path, json={"session_id": "s", "question": "Q"},
                                 headers={"Idempotency-Key": key} if key else {})


def events(body: str) -> list[tuple[str, object]]:
    found = []
    for frame in body.split("\n\n"):
        lines = frame.strip().splitlines()
        if not lines:
            continue
        if lines[0].startswith(":"):
            found.append(("ping", None))
            continue
        kind = lines[0].removeprefix("event: ")
        found.append((kind, json.loads(lines[1].removeprefix("data: "))))
    return found


def asking(*stages, reply=REPLY, pause=0.0):
    calls = []

    async def ask(*args, **kwargs):
        calls.append(args)
        for stage in stages:
            report_stage(stage)
            await asyncio.sleep(pause)
        return reply

    ask.calls = calls
    return ask


async def test_stages_come_in_order_once_each_then_the_chat_body():
    response = await post(stream_app(asking("understanding", "searching", "searching", "drafting", "checking")))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache" and response.headers["x-accel-buffering"] == "no"
    found = events(response.text)
    assert found[:-1] == [("progress", {"stage": stage}) for stage in ("understanding", "searching", "drafting",
                                                                        "checking")]
    assert found[-1][0] == "result" and found[-1][1]["answer"] == "A"


async def test_the_result_is_the_same_body_as_ai_chat():
    plain = await post(stream_app(asking()), path="/ai/chat")
    streamed = events((await post(stream_app(asking("understanding")))).text)
    assert streamed[-1] == ("result", plain.json())


async def test_a_quiet_turn_sends_pings_so_proxies_keep_the_connection():
    response = await post(stream_app(asking("understanding", "drafting", pause=0.25), heartbeat=0.1))
    kinds = [kind for kind, _ in events(response.text)]
    assert kinds[0] == "progress" and kinds[-1] == "result" and "ping" in kinds


async def test_flag_off_means_the_endpoint_does_not_exist():
    response = await post(stream_app(asking(), enabled=False))
    assert response.status_code == 404 and response.json()["code"] == "not_found"


async def test_a_user_must_send_an_idempotency_key():
    ask = asking()
    response = await post(stream_app(ask), key=None)
    assert response.status_code == 422 and response.json()["code"] == "invalid_input"
    assert ask.calls == []


async def test_an_error_before_the_turn_starts_keeps_its_http_status():
    async def busy(*args, **kwargs):
        raise Conflict("Phiên chat đang xử lý một câu hỏi khác; vui lòng chờ.", code="session_busy")

    response = await post(stream_app(busy))
    assert response.status_code == 409 and response.json()["code"] == "session_busy"


async def test_an_error_after_the_stream_opened_is_an_error_event():
    async def fails(*args, **kwargs):
        report_stage("understanding")
        await asyncio.sleep(0)
        raise ServiceUnavailable("ERP không phản hồi", code="erp_unavailable")

    assert events((await post(stream_app(fails))).text) == [
        ("progress", {"stage": "understanding"}),
        ("error", {"code": "erp_unavailable", "detail": "ERP không phản hồi"}),
    ]


async def test_an_unexpected_error_is_an_error_event_without_internals():
    async def crashes(*args, **kwargs):
        report_stage("understanding")
        await asyncio.sleep(0)
        raise RuntimeError("secret internals")

    kind, data = events((await post(stream_app(crashes))).text)[-1]
    assert kind == "error" and data["code"] == "internal_error" and "secret" not in data["detail"]


async def test_the_same_key_again_replays_the_stored_answer_without_asking_twice():
    store, ask = FakeIdempotencyStore(), asking("understanding")
    first = await post(stream_app(ask, store=store))
    again = await post(stream_app(ask, store=store))
    assert len(ask.calls) == 1
    assert events(again.text) == [events(first.text)[-1]]


async def test_a_dropped_connection_still_finishes_and_stores_the_answer():
    store, finished = FakeIdempotencyStore(), asyncio.Event()

    async def slow(*args, **kwargs):
        report_stage("understanding")
        await asyncio.sleep(0.2)
        finished.set()
        return REPLY

    app = stream_app(slow, store=store)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        async with client.stream("POST", "/ai/chat/stream", json={"session_id": "s", "question": "Q"},
                                 headers={"Idempotency-Key": "k1"}) as response:
            async for line in response.aiter_lines():
                if line.startswith("data:"):
                    break  # the user closes the page after the first stage
    await asyncio.wait_for(finished.wait(), 2)
    await asyncio.sleep(0.05)
    unused = asking()
    replay = events((await post(stream_app(unused, store=store))).text)
    assert [kind for kind, _ in replay] == ["result"] and replay[0][1]["message_id"] == REPLY["message_id"]
    assert unused.calls == []


async def test_stage_reports_without_a_listener_do_nothing():
    report_stage("understanding")  # /ai/chat: no listener, no error


async def test_graph_nodes_report_their_stage_when_they_start():
    seen = []

    async def node(state):
        seen.append(("ran", state["n"]))
        return {}

    with listening(lambda kind, data: seen.append((kind, data))):
        await reporting(STAGES["agent_check"], node)({"n": 1})
        await reporting(STAGES.get("agent_respond"), node)({"n": 2})
    assert seen == [("progress", {"stage": "checking"}), ("ran", 1), ("ran", 2)]
    assert set(STAGES.values()) == {"understanding", "replying", "searching", "drafting", "checking", "revising"}


async def test_steps_are_sent_each_time_between_stages_and_belong_to_the_last_stage():
    async def ask(*args, **kwargs):
        report_stage("searching")
        report_step("Tìm được 3 đoạn văn bản liên quan")
        report_step("Tìm được 3 đoạn văn bản liên quan")  # a step repeats; only stages are sent once
        report_stage("searching")
        report_step("  Đọc   2 đoạn\n từ TT 69/2025  ")
        return REPLY

    found = events((await post(stream_app(ask))).text)
    assert found[:-1] == [("progress", {"stage": "searching"}),
                          ("step", {"text": "Tìm được 3 đoạn văn bản liên quan"}),
                          ("step", {"text": "Tìm được 3 đoạn văn bản liên quan"}),
                          ("step", {"text": "Đọc 2 đoạn từ TT 69/2025"})]
    assert found[-1][0] == "result"


async def test_a_long_or_empty_step_is_cut_or_left_out():
    seen = []
    with listening(lambda kind, data: seen.append(data["text"])):
        report_step("x" * 500)
        report_step("   ")
        report_step(None)
    assert len(seen) == 1 and len(seen[0]) == 200 and seen[0].endswith("…")


async def test_graph_nodes_describe_what_they_did_when_they_end():
    seen = []

    async def expand(state):
        return {"context_chunks": [{"chunk_id": "a", "document_number": "69/2025/TT-BTC"},
                                   {"chunk_id": "b", "document_number": "181/2025/NĐ-CP"},
                                   {"chunk_id": "c", "document_number": "69/2025/TT-BTC"}]}

    with listening(lambda kind, data: seen.append((kind, data))):
        await reporting(STAGES["expand_context"], expand, "expand_context")({})
    assert seen == [("progress", {"stage": "searching"}),
                    ("step", {"text": "Đọc 3 đoạn từ 69/2025/TT-BTC, 181/2025/NĐ-CP"})]


async def test_a_failing_description_never_breaks_the_node(monkeypatch):
    from app.modules.tax_qa.workflows import graph

    def broken(name, state, result):
        raise KeyError("x")

    monkeypatch.setattr(graph, "describe", broken)

    async def node(state):
        return {"agent_kept": []}

    with listening(lambda kind, data: None):
        assert await reporting(STAGES["agent_check"], node, "agent_check")({}) == {"agent_kept": []}


async def test_nodes_are_not_described_without_a_listener(monkeypatch):
    from app.modules.tax_qa.workflows import graph

    called = []
    monkeypatch.setattr(graph, "describe", lambda *args: called.append(args) or [])

    async def node(state):
        return {}

    await reporting(STAGES["agent_check"], node, "agent_check")({})
    assert called == []


async def test_reply_pieces_go_out_as_delta_events_in_order_before_the_result():
    async def ask(*args, **kwargs):
        report_stage("replying")
        for text in ("Chào ", "anh", "!"):
            report_delta(text)
            await asyncio.sleep(0)
        return {**REPLY, "answer": "Chào anh!", "intent": "conversation"}

    found = events((await post(stream_app(ask))).text)
    assert found[:-1] == [("progress", {"stage": "replying"}), ("delta", {"text": "Chào "}),
                          ("delta", {"text": "anh"}), ("delta", {"text": "!"})]
    assert found[-1][0] == "result" and found[-1][1]["answer"] == "Chào anh!"


def test_an_empty_piece_is_not_reported():
    seen = []
    with listening(lambda kind, data: seen.append(kind)):
        report_delta("")
    assert seen == []
