"""Spec 6.4: relation targets and checks; ambiguous numbers list their candidates in the error body."""

from datetime import date

import httpx
import pytest
from fastapi import FastAPI

from app.entrypoints.errors import install_error_handlers
from app.modules.ingestion.domain.relations import RelationSpec, RelationTarget, pick_target, validate_relations
from app.shared.errors import InvalidInput

SOURCE = "source"
D = date(2026, 7, 1)


def target(id_: str, status: str = "active", starts: date | None = date(2020, 1, 1), number: str | None = None):
    return RelationTarget(id_, number or f"{id_}/2020", f"Văn bản {id_}", status, starts)


TARGETS = {t.id: t for t in (target("a"), target("b"), target("draft", status="in_review"))}


def check(*relations, edges=frozenset(), source_from=D, existing=frozenset()):
    validate_relations(SOURCE, source_from, list(relations), TARGETS, set(edges), existing)


def test_valid_relations_pass():
    check(RelationSpec("a", "replaces", D), RelationSpec("b", "amends", None, ("Điều 3",)))
    check()


@pytest.mark.parametrize(
    ("relation", "message"),
    [
        (RelationSpec(SOURCE, "replaces", D), "itself"),
        (RelationSpec("a", "replaces", None), "effective_from"),
        (RelationSpec("a", "repeals", None), "effective_from"),
        (RelationSpec("a", "amends", D, ()), "affected path"),
        (RelationSpec("a", "amends", D, ("  ",)), "affected path"),
        (RelationSpec("missing", "replaces", D), "does not exist"),
        (RelationSpec("draft", "replaces", D), "active target"),
        (RelationSpec("a", "replaces", date(2019, 1, 1)), "after"),
        (RelationSpec("a", "amends", date(2019, 1, 1), ("Điều 1",)), "after"),
        (RelationSpec("a", "merges", D), "Unknown relation type"),
    ],
)
def test_invalid_relations_are_422(relation, message):
    with pytest.raises(InvalidInput, match=message) as exc:
        check(relation)
    assert exc.value.code == "invalid_relation"


def test_two_relations_to_one_target_are_refused():
    with pytest.raises(InvalidInput, match="More than one relation"):
        check(RelationSpec("a", "replaces", D), RelationSpec("a", "amends", D, ("Điều 1",)))


def test_amends_needs_a_date_on_the_relation_or_the_document():
    check(RelationSpec("a", "amends", None, ("Điều 1",)))  # the document's own effective_from is used
    with pytest.raises(InvalidInput, match="effective_from"):
        check(RelationSpec("a", "amends", None, ("Điều 1",)), source_from=None)


def test_an_existing_relation_to_a_no_longer_active_target_can_be_saved_again():
    check(RelationSpec("draft", "replaces", D), existing={"draft"})
    with pytest.raises(InvalidInput, match="active target"):
        check(RelationSpec("draft", "replaces", D))


def test_an_existing_pathless_amends_can_be_saved_again_but_a_new_one_cannot():
    check(RelationSpec("a", "amends", D, ()), existing={"a"})  # a legacy catalog relation, re-saved by PUT
    with pytest.raises(InvalidInput, match="affected path"):
        check(RelationSpec("b", "amends", D, ()), existing={"a"})
    with pytest.raises(InvalidInput, match="affected path"):  # blank paths are still refused
        check(RelationSpec("a", "amends", D, ("  ",)), existing={"a"})


def test_a_replaces_cycle_is_refused():
    with pytest.raises(InvalidInput, match="cycle") as exc:
        check(RelationSpec("a", "replaces", D), edges={("a", "b"), ("b", SOURCE)})
    assert exc.value.code == "invalid_relation"
    check(RelationSpec("a", "replaces", D), edges={("a", "b")})


def test_relation_spec_round_trips_through_json():
    spec = RelationSpec("a", "amends", D, ("Điều 3",), "sửa khoản 2")
    assert spec.to_json() == {"target_document_id": "a", "relation_type": "amends", "effective_from": "2026-07-01",
                              "affected_paths": ["Điều 3"], "note": "sửa khoản 2"}
    assert RelationSpec.from_json(spec.to_json()) == spec


def test_pick_target_by_number_needs_exactly_one_match_other_than_the_source():
    one = [target("a", number="68/2026/NĐ-CP"), target(SOURCE, number="68/2026/NĐ-CP")]
    assert pick_target("68/2026/NĐ-CP", one, SOURCE) == "a"
    with pytest.raises(InvalidInput) as missing:
        pick_target("1/2026/TT", [], SOURCE)
    assert missing.value.code == "invalid_relation"
    two = [target("a", number="68/2026/NĐ-CP"), target("b", number="68/2026/NĐ-CP")]
    with pytest.raises(InvalidInput) as ambiguous:
        pick_target("68/2026/NĐ-CP", two, SOURCE)
    assert ambiguous.value.code == "ambiguous_relation_target"
    assert [c["document_id"] for c in ambiguous.value.extra["candidates"]] == ["a", "b"]


async def test_error_body_carries_extra_fields_but_never_overrides_code_or_detail():
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/boom")
    async def boom():
        raise InvalidInput("ambiguous", code="ambiguous_relation_target",
                           extra={"candidates": [{"document_id": "a"}], "code": "spoofed"})

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        response = await client.get("/boom")
    assert response.status_code == 422
    assert response.json() == {"code": "ambiguous_relation_target", "detail": "ambiguous",
                               "candidates": [{"document_id": "a"}]}
