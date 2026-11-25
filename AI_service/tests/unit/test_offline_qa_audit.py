"""Offline auditing must reject changed evidence and cannot contact remote providers."""

import json
import socket
from datetime import date

import pytest

from scripts.audit_offline_qa import audit_saved, block_external_sockets, digest, valid_on


@pytest.fixture
def saved_evidence(tmp_path):
    golden = tmp_path / "gold.jsonl"
    golden.write_text("{}\n", encoding="utf-8")
    source = tmp_path / "source.json"
    review = tmp_path / "review.json"
    row = {
        "question_id": "synthetic",
        "status": "answered",
        "confidence": 1,
        "needs_expert": False,
        "answer": "Kết luận tổng hợp",
        "citations": [
            {
                "label": "C1",
                "chunk_id": "one",
                "document_number": "TEST",
                "structure_path": "Điều 1",
                "quote": "Nội dung tổng hợp.",
            }
        ],
        "retrieval": {
            "expanded": [
                {
                    "chunk_id": "one",
                    "document_number": "TEST",
                    "structure_path": "Điều 1",
                    "content": "NỘI DUNG TỔNG HỢP. Điều kiện khác.",
                }
            ]
        },
    }
    data = {"manifest": {"dataset_sha256": digest(golden)}, "outcomes": [row]}
    judgement = {
        "source_sha256": "",
        "reviewer": "local test",
        "scope": "synthetic",
        "reviews": [{"id": "synthetic", "verdict": "partial_basis", "note": "test"}],
    }

    def save():
        source.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        judgement["source_sha256"] = digest(source)
        review.write_text(json.dumps(judgement, ensure_ascii=False), encoding="utf-8")

    save()
    return source, review, golden, data, judgement, save


def test_matching_quote_is_distinct_from_supported_conclusion(saved_evidence):
    source, review, golden, *_ = saved_evidence
    result = audit_saved(source, review, golden)
    assert result["quotes"] == {"total": 1, "matched": 1, "identities_matched": 1}
    assert result["high_confidence_concerning_ids"] == ["synthetic"]
    assert result["human_tax_expert_validated"] is False


@pytest.mark.parametrize(
    "field,value", [("chunk_id", "other"), ("structure_path", "Điều 2"), ("document_number", "OTHER")]
)
def test_identical_quote_from_wrong_passage_is_detected(saved_evidence, field, value):
    source, review, golden, data, _, save = saved_evidence
    data["outcomes"][0]["citations"][0][field] = value
    save()
    result = audit_saved(source, review, golden)
    assert result["quotes"]["matched"] == 1 and result["quotes"]["identities_matched"] == 0


@pytest.mark.parametrize("label", ["C0", "C2", "C-1", "C1 trailing", "bad"])
def test_invalid_label_does_not_select_a_passage(saved_evidence, label):
    source, review, golden, data, _, save = saved_evidence
    data["outcomes"][0]["citations"][0]["label"] = label
    save()
    result = audit_saved(source, review, golden)
    assert result["quotes"]["matched"] == result["quotes"]["identities_matched"] == 0


def test_modified_saved_source_is_rejected(saved_evidence):
    source, review, golden, *_ = saved_evidence
    source.write_text(source.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(ValueError, match="saved source"):
        audit_saved(source, review, golden)


def test_changed_golden_dataset_is_rejected(saved_evidence):
    source, review, golden, *_ = saved_evidence
    golden.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="Golden dataset"):
        audit_saved(source, review, golden)


@pytest.mark.parametrize("change", ["missing", "duplicate_review", "duplicate_outcome"])
def test_incomplete_or_duplicate_review_ids_are_rejected(saved_evidence, change):
    source, review, golden, data, judgement, save = saved_evidence
    if change == "missing":
        judgement["reviews"] = []
    elif change == "duplicate_review":
        judgement["reviews"] *= 2
    else:
        data["outcomes"] *= 2
    save()
    with pytest.raises(ValueError, match="coverage"):
        audit_saved(source, review, golden)


def test_effective_end_is_exclusive_and_missing_bounds_are_open():
    day = date(2031, 1, 1)
    assert valid_on(None, None, day)
    assert valid_on(day, None, day)
    assert not valid_on(None, day, day)
    assert not valid_on(date(2031, 1, 2), None, day)


def test_offline_guard_blocks_remote_dns_and_direct_ips_before_connecting(monkeypatch):
    connected, looked_up = [], []
    monkeypatch.setattr(socket.socket, "connect", lambda sock, addr: connected.append(addr))
    monkeypatch.setattr(socket.socket, "connect_ex", lambda sock, addr: connected.append(addr))
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **kw: looked_up.append(host))
    for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "TOKENIZERS_PARALLELISM"):
        monkeypatch.setenv(name, "test")
    block_external_sockets()
    for host in ("openrouter.ai", "huggingface.co", "8.8.8.8", "2001:4860:4860::8888"):
        with pytest.raises(RuntimeError, match="External network"):
            socket.getaddrinfo(host, 443)
        with pytest.raises(RuntimeError, match="External network"):
            socket.socket.connect(object(), (host, 443))
        with pytest.raises(RuntimeError, match="External network"):
            socket.socket.connect_ex(object(), (host, 443))
    assert connected == looked_up == []
    for host in ("localhost", "127.0.0.1", "::1"):
        socket.getaddrinfo(host, 5433)
        socket.socket.connect(object(), (host, 5433))
    assert len(connected) == len(looked_up) == 3


@pytest.mark.parametrize("updates", [{"embedding_provider": "openrouter"}, {"enable_jev": True}])
async def test_local_diagnostic_rejects_paid_modes_before_database_or_model_calls(monkeypatch, tmp_path, updates):
    from app.config import Settings
    from scripts.diagnose_local_retrieval import diagnose

    settings = Settings(_env_file=None, **updates)
    monkeypatch.setattr("app.config.get_settings", lambda: settings)
    output = tmp_path / "never-created.json"
    with pytest.raises(ValueError, match="no paid-provider fallback"):
        await diagnose(tmp_path / "missing-frozen.json", tmp_path / "missing-gold.jsonl", output)
    assert not output.exists()
