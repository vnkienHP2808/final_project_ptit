import pytest

from app.config import Settings
from tests.eval.manifest import replay_manifest, require_same_manifest


def test_snapshot_binds_prompts_frozen_data_and_non_secret_settings(tmp_path):
    frozen = tmp_path / "frozen.json"
    frozen.write_text('{"questions":{}}', encoding="utf-8")
    settings = Settings(_env_file=None, openrouter_api_key="MUST_NOT_LEAK")
    one = replay_manifest(["test/model"], ["v3"], "dev", frozen, settings)
    assert "MUST_NOT_LEAK" not in str(one)
    assert "{{history}}" in one["prompts"]["answer_with_citation.v3.md"]
    assert one["runtime_prompt_versions"]["support"] == "v7"
    assert set(one["prompts"]) == {
        "answer_with_citation.v3.md",
        "citation_support.v7.md",
        "intent_classify.v5.md",  # TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES on by default (Báo cáo 9.123)
        "conversation.v3.md",
        "query_rewrite.v6.md",
        "clarify_question.v4.md",
        "missing_info.v1.md",
    }
    assert one["evaluation_kind"] == "frozen_replay"
    assert one["settings"]["local_embedding_model"] == settings.local_embedding_model
    frozen.write_text('{"questions":{"q":{}}}', encoding="utf-8")
    two = replay_manifest(["test/model"], ["v3"], "dev", frozen, settings)
    assert one["sha256"] != two["sha256"]
    with pytest.raises(ValueError, match="snapshot"):
        require_same_manifest({"manifest": one, "outcomes": [{}]}, two)
    require_same_manifest({"manifest": one, "outcomes": [{}]}, one)


def test_historical_results_without_manifest_cannot_be_resumed():
    with pytest.raises(ValueError, match="manifest"):
        require_same_manifest({"outcomes": [{}]}, {"sha256": "new"})


async def test_frozen_context_is_immutable_and_incomplete_context_replays_safely(tmp_path, monkeypatch):
    from app.shared.errors import IncompleteLegalContext
    from tests.eval import compare_prompts

    monkeypatch.setattr(compare_prompts, "FROZEN_DIR", tmp_path)
    old = compare_prompts.frozen_path("test", "locked")
    old.write_text("unchanged", encoding="utf-8")
    with pytest.raises(ValueError, match="không ghi đè"):
        await compare_prompts.freeze("test", "locked")
    assert old.read_text(encoding="utf-8") == "unchanged"
    with pytest.raises(ValueError, match="context-tag"):
        compare_prompts.frozen_path("test", "../outside")
    with pytest.raises(IncompleteLegalContext):
        await compare_prompts.FrozenRetrieval({"context_incomplete": True}).expand_context([])
