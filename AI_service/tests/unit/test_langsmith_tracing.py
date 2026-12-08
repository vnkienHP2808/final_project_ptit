"""LangSmith tracing: off by default; when on, each flow is one root run with LangGraph nodes and LLM calls under it.
No test sends anything to LangSmith: the client is replaced by one that records the runs it is given."""

import json
from typing import TypedDict

import httpx
import langsmith
import pytest
import respx
from langgraph.graph import END, START, StateGraph

from app.config import Settings
from app.infrastructure.llm.gateway import LLMGateway
from app.shared import langsmith_tracing
from app.shared.langsmith_tracing import flow_run
from app.shared.tracing import TraceContext
from tests.conftest import TEST_BASE_URL, chat_completion_json

CHAT_URL = f"{TEST_BASE_URL}/chat/completions"


class RecordingClient(langsmith.Client):
    """A real Client (the wrappers check its type) whose network methods only record."""

    def __init__(self, **options):
        super().__init__(api_key="ls-test", api_url="http://langsmith.invalid", auto_batch_tracing=False)
        self.options = options
        self.created: list[dict] = []

    def create_run(self, name, inputs=None, run_type=None, **kwargs):
        self.created.append({"name": name, "inputs": inputs, "run_type": run_type, **kwargs})

    def update_run(self, run_id, **kwargs):
        return None

    def flush(self):
        return None


def make_settings(**overrides) -> Settings:
    return Settings(_env_file=None, openrouter_api_key="test-key", llm_base_url=TEST_BASE_URL, llm_max_retries=0,
                    internal_jwt_secret="unit-secret-0123456789abcdef0123456789", **overrides)


@pytest.fixture(autouse=True)
def tracing_off_after_each_test(monkeypatch):
    monkeypatch.setattr(langsmith, "Client", RecordingClient)
    yield
    langsmith_tracing.deactivate()


def test_tracing_is_off_by_default_and_needs_a_key():
    assert make_settings().langsmith_tracing is False
    assert LLMGateway(make_settings()).langsmith is False
    assert LLMGateway(make_settings(langsmith_tracing=True)).langsmith is False  # no key
    assert not langsmith_tracing.is_active()


def test_an_explicit_client_is_never_wrapped():
    from openai import AsyncOpenAI

    client = AsyncOpenAI(base_url=TEST_BASE_URL, api_key="k")
    gateway = LLMGateway(make_settings(langsmith_tracing=True, langsmith_api_key="ls-key"), client=client)
    assert gateway.client is client and gateway.langsmith is False


@respx.mock
async def test_off_sends_no_langsmith_fields_and_opens_no_run():
    route = respx.post(CHAT_URL).mock(return_value=httpx.Response(200, json=chat_completion_json("ok")))
    gateway = LLMGateway(make_settings())
    with flow_run(TraceContext(flow="tax_qa"), "tax_qa"):
        assert langsmith.get_current_run_tree() is None
        await gateway.text_completion("answer", "sys", "q")
    assert "langsmith_extra" not in json.loads(route.calls[0].request.read())


@respx.mock
async def test_on_nests_graph_nodes_and_llm_calls_under_the_flow_run():
    route = respx.post(CHAT_URL).mock(return_value=httpx.Response(200, json=chat_completion_json("trả lời")))
    gateway = LLMGateway(make_settings(langsmith_tracing=True, langsmith_api_key="ls-key",
                                       langsmith_project="smallbiz-test", langsmith_hide_inputs=True))
    assert gateway.langsmith and langsmith_tracing.is_active()
    client = langsmith_tracing._client
    assert client.options["hide_inputs"] is True and client.options["hide_outputs"] is False

    class State(TypedDict):
        question: str
        answer: str

    async def answer_node(state: State) -> dict:
        return {"answer": await gateway.text_completion("answer", "sys", state["question"])}

    graph = StateGraph(State)
    graph.add_node("answer_node", answer_node)
    graph.add_edge(START, "answer_node")
    graph.add_edge("answer_node", END)
    trace = TraceContext(flow="tax_qa", session_id="s-1")
    with flow_run(trace, "tax_qa", {"question": "Thuế GTGT?"}):
        final = await graph.compile().ainvoke({"question": "Thuế GTGT?", "answer": ""})

    assert final["answer"] == "trả lời"
    assert "langsmith_extra" not in json.loads(route.calls[0].request.read())  # the wrapper keeps it off the wire
    runs = {run["name"]: run for run in client.created}
    assert {"tax_qa", "answer_node", "llm:answer"} <= set(runs)
    root = runs["tax_qa"]
    assert root["extra"]["metadata"]["trace_id"] == trace.trace_id
    assert root["extra"]["metadata"]["session_id"] == "s-1"
    assert all(run["session_name"] == "smallbiz-test" for run in client.created)
    assert all(str(run["trace_id"]) == str(root["id"]) for run in client.created)
    assert str(runs["llm:answer"]["parent_run_id"]) == str(runs["answer_node"]["id"])
    assert runs["llm:answer"]["extra"]["metadata"]["task"] == "answer"


async def test_a_langsmith_failure_never_fails_the_flow(monkeypatch):
    langsmith_tracing.activate("ls-key", "p")

    def broken(*args, **kwargs):
        raise RuntimeError("langsmith down")

    monkeypatch.setattr(langsmith, "trace", broken)
    ran = False
    with flow_run(TraceContext(flow="ingestion"), "ingestion"):
        ran = True
    assert ran


@respx.mock
async def test_on_a_streamed_reply_still_reaches_the_reader_piece_by_piece_and_keeps_its_usage():
    from tests.unit.test_llm_gateway import piece, sse, usage_chunk

    respx.post(CHAT_URL).mock(return_value=sse(piece("Chào "), piece("anh"), usage_chunk()))
    gateway = LLMGateway(make_settings(langsmith_tracing=True, langsmith_api_key="ls-key"))
    seen: list[str] = []
    trace = TraceContext(flow="tax_qa")
    with flow_run(trace, "tax_qa"):
        text = await gateway.stream_text("conversation", "sys", "user", seen.append, trace=trace, node_name="reply")
    assert text == "Chào anh" and seen == ["Chào ", "anh"]
    assert next(e for e in trace.events if e.node_name == "reply").output_tokens == 6
    assert "llm:conversation" in {run["name"] for run in langsmith_tracing._client.created}


def test_images_never_go_to_langsmith_while_text_inputs_still_do():
    LLMGateway(make_settings(langsmith_tracing=True, langsmith_api_key="ls-key"))
    hide = langsmith_tracing._client.options["hide_inputs"]
    assert callable(hide)
    url = "data:image/jpeg;base64," + "A" * 5000
    inputs = {"model": "google/gemini-2.5-flash", "messages": [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": [{"type": "text", "text": "Trang 1/1: trích sản phẩm trong ảnh này."},
                                     {"type": "image_url", "image_url": {"url": url}}]}]}

    sent = json.dumps(hide(inputs), ensure_ascii=False)

    assert "base64,AAAA" not in sent
    assert "Trang 1/1: trích sản phẩm trong ảnh này." in sent
    assert inputs["messages"][1]["content"][1]["image_url"]["url"] == url  # không sửa lời nhắn thật gửi model


def test_hiding_all_inputs_still_hides_everything():
    LLMGateway(make_settings(langsmith_tracing=True, langsmith_api_key="ls-key", langsmith_hide_inputs=True))
    assert langsmith_tracing._client.options["hide_inputs"] is True
