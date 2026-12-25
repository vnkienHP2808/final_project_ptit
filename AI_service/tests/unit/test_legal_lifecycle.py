"""Spec 4.4/6.3: every lifecycle transition, the effective-date rule and the version diff."""

from datetime import date

import pytest

from app.modules.ingestion.domain.lifecycle import (
    DOCUMENT_STATUSES,
    DOCUMENT_TRANSITIONS,
    VERSION_STATUSES,
    VERSION_TRANSITIONS,
    check_dates,
    diff_versions,
    document_status_after_ingestion,
    effective_status,
    follow_document_dates,
    next_document_status,
    next_version_status,
    require_reason,
    version_snapshot,
)
from app.shared.errors import Conflict, InvalidInput

ON = date(2026, 10, 29)

VALID_DOCUMENT = [
    ("upload_version", "active", "active"),
    ("upload_version", "rejected", "pending"),
    ("upload_version", "failed", "pending"),
    ("publish", "in_review", "active"),
    ("publish", "active", "active"),
    ("reject", "in_review", "rejected"),
    ("reject", "active", "active"),
    ("reject", "withdrawn", "withdrawn"),  # a draft uploaded while active, then the document was withdrawn
    ("restore", "active", "active"),
    ("withdraw", "active", "withdrawn"),
    ("reinstate", "withdrawn", "active"),
]
VALID_VERSION = [
    ("publish", "in_review", "published"),
    ("reject", "in_review", "rejected"),
    ("restore", "published", "published"),
]


@pytest.mark.parametrize(("event", "current", "expected"), VALID_DOCUMENT)
def test_valid_document_transitions(event, current, expected):
    assert next_document_status(current, event) == expected


def test_every_other_document_transition_is_a_409():
    valid = {(event, current) for event, current, _ in VALID_DOCUMENT}
    assert valid == {(event, current) for event, table in DOCUMENT_TRANSITIONS.items() for current in table}
    for event in DOCUMENT_TRANSITIONS:
        for current in DOCUMENT_STATUSES:
            if (event, current) in valid:
                continue
            with pytest.raises(Conflict) as exc:
                next_document_status(current, event)
            assert exc.value.code == "invalid_state", (event, current)


@pytest.mark.parametrize(("event", "current", "expected"), VALID_VERSION)
def test_valid_version_transitions(event, current, expected):
    assert next_version_status(current, event) == expected


def test_every_other_version_transition_is_a_409_and_ingesting_is_not_ready():
    valid = {(event, current) for event, current, _ in VALID_VERSION}
    assert valid == {(event, current) for event, table in VERSION_TRANSITIONS.items() for current in table}
    for event in VERSION_TRANSITIONS:
        for current in VERSION_STATUSES:
            if (event, current) in valid:
                continue
            with pytest.raises(Conflict) as exc:
                next_version_status(current, event)
            assert exc.value.code == ("version_not_ready" if current == "ingesting" else "invalid_state")


@pytest.mark.parametrize(
    ("current", "succeeded", "expected"),
    [("pending", True, "in_review"), ("pending", False, "failed"), ("active", True, "active"),
     ("active", False, "active"), ("withdrawn", True, "withdrawn")],
)
def test_only_a_never_published_document_follows_its_draft(current, succeeded, expected):
    assert document_status_after_ingestion(current, succeeded) == expected


def test_dates_must_be_increasing_and_open_ends_are_fine():
    check_dates(None, None)
    check_dates(date(2026, 1, 1), None)
    check_dates(date(2026, 1, 1), date(2026, 1, 2))
    with pytest.raises(InvalidInput) as exc:
        check_dates(date(2026, 1, 1), date(2026, 1, 1))
    assert exc.value.code == "invalid_dates"


def test_reason_is_required_and_trimmed():
    assert require_reason("  sai số hiệu  ") == "sai số hiệu"
    with pytest.raises(InvalidInput) as exc:
        require_reason("   ")
    assert exc.value.code == "reason_required"


def test_version_snapshot_keeps_metadata_fields_only_and_serializes_dates():
    snapshot = version_snapshot({"title": "T", "effective_from": date(2026, 1, 1), "uploaded_by": 7}, ["VAT"])
    assert snapshot == {"title": "T", "effective_from": "2026-01-01", "tax_types": ["VAT"]}
    assert version_snapshot({"title": "T"}) == {"title": "T"}


def test_new_document_dates_reach_only_chunks_that_carried_the_old_dates():
    chunks = [
        ("a", date(2026, 1, 1), None),
        ("b", date(2026, 1, 1), date(2026, 6, 1)),  # closed early by an amendment: keeps its own end
        ("c", date(2026, 3, 1), None),  # starts later than the document: keeps its own start
    ]
    updates = follow_document_dates(chunks, date(2026, 1, 1), None, date(2026, 2, 1), date(2027, 1, 1))
    assert updates == {
        "a": (date(2026, 2, 1), date(2027, 1, 1)),
        "b": (date(2026, 2, 1), date(2026, 6, 1)),
        "c": (date(2026, 3, 1), date(2027, 1, 1)),
    }
    assert follow_document_dates(chunks, date(2026, 1, 1), None, date(2026, 1, 1), None) == {}


def test_a_date_change_that_would_invert_a_chunk_window_is_refused():
    with pytest.raises(InvalidInput) as exc:
        follow_document_dates([("b", date(2026, 1, 1), date(2026, 6, 1))], date(2026, 1, 1), None,
                              date(2026, 7, 1), None)
    assert exc.value.code == "invalid_dates"


def test_diff_reports_added_removed_and_changed_paths():
    active = [("Điều 1", "x"), ("Điều 2 > Khoản 1", "y"), ("Điều 3", "z")]
    draft = [("Điều 1", "x"), ("Điều 2 > Khoản 1", "y2"), ("Điều 4", "w")]
    assert diff_versions(active, draft) == {"added": ["Điều 4"], "removed": ["Điều 3"], "changed": ["Điều 2 > Khoản 1"]}


@pytest.mark.parametrize(
    ("status", "starts", "ends", "ended_by", "expected"),
    [
        ("active", date(2026, 1, 1), None, None, "active"),
        ("active", date(2026, 1, 1), date(2026, 7, 1), "replaces", "superseded"),  # replaced, end date passed
        ("active", date(2026, 1, 1), date(2026, 7, 1), "repeals", "expired"),
        ("active", date(2026, 1, 1), date(2026, 7, 1), None, "expired"),  # ended by its own effective_to
        ("active", date(2026, 1, 1), date(2027, 1, 1), None, "active"),  # replaced later: still in force today
        ("active", date(2027, 1, 1), None, None, "not_yet_effective"),
        ("withdrawn", date(2026, 1, 1), None, "replaces", "withdrawn"),
        ("superseded", None, None, None, "superseded"),  # legacy stored status is kept
        ("in_review", None, None, None, "in_review"),
    ],
)
def test_effective_status_is_computed_from_dates_and_incoming_relations(status, starts, ends, ended_by, expected):
    assert effective_status(status, starts, ends, ON, ended_by) == expected


def test_diff_ignores_the_order_of_repeated_paths():
    assert diff_versions([("P", "a"), ("P", "b")], [("P", "b"), ("P", "a")]) == {"added": [], "removed": [],
                                                                               "changed": []}
    assert diff_versions([], [("P", "a")])["added"] == ["P"]
