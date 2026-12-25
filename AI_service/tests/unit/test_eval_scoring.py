from tests.eval.run_eval import GoldenItem, score


def item(**overrides) -> GoldenItem:
    fields = {
        "id": "q",
        "question": "?",
        "expected_document": "99/2099/TT-TEST",
        "expected_path": "Điều 3",
        "must_refuse": False,
    }
    fields.update(overrides)
    return GoldenItem(**fields)


def answer(citations=None, clarification=None, confidence=0.8, needs_expert=False, latency=1.0) -> dict:
    return {
        "citations": citations or [],
        "clarification": clarification,
        "confidence": confidence,
        "needs_expert": needs_expert,
        "latency_s": latency,
    }


def test_score_counts_matching_citation_and_refusals() -> None:
    items = [
        item(id="a"),
        item(id="b", expected_path="Điều 4"),
        item(id="c", expected_document=None, expected_path=None, must_refuse=True),
        item(id="d", expected_document=None, expected_path=None, must_refuse=True),
    ]
    answers = {
        "a": answer([{"document_number": "99/2099/TT-TEST", "structure_path": "Điều 3 > Khoản 1–3"}], latency=2.0),
        "b": answer([{"document_number": "99/2099/TT-TEST", "structure_path": "Điều 3"}], latency=4.0),
        "c": answer(clarification="Bạn hỏi loại thuế nào?", confidence=0.0),
        "d": answer([{"document_number": "X", "structure_path": "Điều 1"}], needs_expert=True),
    }

    report = score(items, answers)

    assert report["citation_accuracy"] == 0.5
    assert report["refusal_accuracy"] == 0.5
    assert report["answerable"] == 2 and report["unanswerable"] == 2
    assert report["mean_latency_s"] == 2.0
    assert report["needs_expert_rate"] == 0.25
    assert [r["id"] for r in report["failures"]] == ["b", "d"]


def test_low_confidence_uncited_answer_counts_as_refusal() -> None:
    report = score(
        [item(id="x", expected_document=None, expected_path=None, must_refuse=True)],
        {"x": answer(confidence=0.2)},
    )
    assert report["refusal_accuracy"] == 1.0
