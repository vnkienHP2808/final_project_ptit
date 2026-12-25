"""Reviewer use cases on calculator rules over an in-memory unit of work (calculator spec 9, 5.3)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.modules.calculators.application.ports import Actor
from app.modules.calculators.application.rules_admin import CalculatorRulesService, RuleCreate
from app.shared.errors import Conflict, InvalidInput, NotFound

DOC, VERSION, CHUNK = "doc-1", "ver-1", "chunk-1"
QUOTE = "Thuế suất thuế thu nhập doanh nghiệp là 20%"
ACTOR = Actor(7, ("TAX_REVIEWER",))


class FakeUoW:
    """Implements CalculatorRulesUnitOfWork over plain dicts shared through `store`."""

    def __init__(self, store: dict) -> None:
        self.store = store

    async def __aenter__(self):
        self.pending_audit: list[dict] = []
        self.snapshot = {rid: dict(row) for rid, row in self.store["rules"].items()}
        return self

    async def __aexit__(self, *exc) -> None:
        return None

    async def commit(self) -> None:
        self.store["rules"] = self.snapshot
        self.store["audit"].extend(self.pending_audit)

    async def lock_key(self, rule_key: str) -> None:
        self.store["locks"].append(rule_key)

    async def lock_rule(self, rule_id: str) -> dict | None:
        row = self.snapshot.get(rule_id)
        if row is not None:
            await self.lock_key(row["rule_key"])
        return dict(row) if row else None

    async def document(self, document_id: str) -> dict | None:
        return self.store["documents"].get(document_id)

    async def active_chunks(self, version_id: str, structure_path: str) -> list[tuple[str, str]]:
        return [(c["id"], c["content"]) for c in self.store["chunks"]
                if c["version_id"] == version_id and c["path"] == structure_path and c["status"] == "active"]

    async def incoming_relation_ids(self, document_id: str) -> list[str]:
        return list(self.store["relations"].get(document_id, []))

    async def rules_for_key(self, rule_key: str) -> list[dict]:
        return [dict(r) for r in self.snapshot.values() if r["rule_key"] == rule_key and r["status"] != "retired"]

    async def add_rule(self, fields: dict) -> dict:
        self.store["seq"] += 1
        now = self.store["now"] + timedelta(seconds=self.store["seq"])
        row = {"id": f"rule-{self.store['seq']}", "tax_type": "CIT", "review_reason": None,
               "created_at": now.isoformat(), "updated_at": now.isoformat(), **fields}
        row["value"] = str(row["value"]) if row["value"] is not None else None
        row["verified_at"] = row["verified_at"].isoformat()
        self.snapshot[row["id"]] = row
        return dict(row)

    async def update_rule(self, rule_id: str, changes: dict) -> dict:
        self.store["seq"] += 1
        row = self.snapshot[rule_id]
        row.update({k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in changes.items()})
        row["updated_at"] = (self.store["now"] + timedelta(seconds=self.store["seq"])).isoformat()
        return dict(row)

    async def add_audit(self, actor, action, rule_id, before, after, reason) -> None:
        self.pending_audit.append({"actor_id": actor.user_id, "action": action, "rule_id": rule_id,
                                   "before": before, "after": after, "reason": reason})

    async def rule_view(self, rule_id: str, year: int) -> dict | None:
        row = self.snapshot.get(rule_id)
        return {**row, "validity": {"ok": True, "problems": []}} if row else None

    async def rule_detail(self, rule_id: str, year: int) -> dict | None:
        return await self.rule_view(rule_id, year)

    async def list_rules(self, status, period, year) -> list[dict]:
        rows = [r for r in self.store["rules"].values() if status is None or r["status"] == status]
        return [{**r, "validity": {"ok": True, "problems": []}}
                for r in sorted(rows, key=lambda r: (r["rule_key"], r["period_from"]))]


@pytest.fixture
def store():
    return {
        "rules": {}, "audit": [], "locks": [], "seq": 0, "now": datetime(2026, 10, 29, tzinfo=UTC),
        "documents": {DOC: {"id": DOC, "status": "active", "active_version_id": VERSION,
                            "document_number": "113/VBHN-VPQH"}},
        "chunks": [{"id": CHUNK, "version_id": VERSION, "path": "Điều 10", "status": "active",
                    "content": "1. Thuế suất thuế   thu nhập doanh nghiệp\nlà 20%, trừ trường hợp ..."}],
        "relations": {DOC: ["rel-1"]},
    }


@pytest.fixture
def service(store):
    return CalculatorRulesService(lambda: FakeUoW(store))


def payload(**changes) -> RuleCreate:
    fields = dict(rule_key="cit.rate.standard", value=Decimal("0.20"), unit="rate",
                  conditions={"revenue_min_exclusive": "50000000000"},
                  period_from=2025, period_to=None, legal_document_id=DOC, structure_path="Điều 10",
                  source_quote=QUOTE, reason="Seed", supersedes_rule_id=None)
    return RuleCreate(**{**fields, **changes})


async def test_create_stores_the_verified_basis_and_one_audit(service, store):
    created = await service.create(ACTOR, payload())
    assert created["chunk_id"] == CHUNK and created["verified_version_id"] == VERSION
    assert created["verified_relation_ids"] == ["rel-1"] and created["status"] == "active"
    assert created["created_by"] == created["verified_by"] == 7 and created["value"] == "0.20"
    assert created["validity"] == {"ok": True, "problems": []}
    [audit] = store["audit"]
    assert audit["action"] == "create" and audit["before"] is None and audit["after"]["id"] == created["id"]
    assert audit["reason"] == "Seed" and store["locks"] == ["cit.rate.standard"]


async def test_bad_conditions_are_invalid_input(service, store):
    with pytest.raises(InvalidInput) as caught:
        await service.create(ACTOR, payload(conditions={"revenue_max": "1"}))
    assert caught.value.code == "invalid_input" and store["audit"] == []


async def test_inactive_document_is_invalid_input(service, store):
    store["documents"][DOC]["status"] = "withdrawn"
    with pytest.raises(InvalidInput) as caught:
        await service.create(ACTOR, payload())
    assert caught.value.code == "invalid_input"


async def test_absent_quote_is_quote_not_found(service, store):
    with pytest.raises(InvalidInput) as caught:
        await service.create(ACTOR, payload(source_quote="Thuế suất là 25%"))
    assert caught.value.code == "quote_not_found"


async def test_quote_only_in_a_staged_chunk_is_not_found(service, store):
    store["chunks"] = [{**store["chunks"][0], "status": "staged"}]
    with pytest.raises(InvalidInput) as caught:
        await service.create(ACTOR, payload())
    assert caught.value.code == "quote_not_found"


async def test_two_matching_chunks_are_ambiguous(service, store):
    store["chunks"].append({**store["chunks"][0], "id": "chunk-2"})
    with pytest.raises(Conflict) as caught:
        await service.create(ACTOR, payload())
    assert caught.value.code == "quote_ambiguous"


async def test_overlap_is_refused(service, store):
    await service.create(ACTOR, payload())
    with pytest.raises(Conflict) as caught:
        await service.create(ACTOR, payload(period_from=2026))
    assert caught.value.code == "rule_overlap" and len(store["audit"]) == 1


async def test_supersedes_closes_the_old_period_in_one_audit(service, store):
    old = await service.create(ACTOR, payload())
    new = await service.create(ACTOR, payload(period_from=2027, supersedes_rule_id=old["id"]))
    assert store["rules"][old["id"]]["period_to"] == 2026 and new["period_from"] == 2027
    created = store["audit"][1]
    assert created["action"] == "create" and created["rule_id"] == new["id"]
    assert created["before"]["superseded"]["period_to"] is None
    assert created["after"]["superseded"]["period_to"] == 2026 and created["after"]["rule"]["id"] == new["id"]
    assert len(store["audit"]) == 2


async def test_supersedes_cannot_start_on_or_before_the_old_row(service, store):
    old = await service.create(ACTOR, payload(period_from=2025))
    with pytest.raises(Conflict) as caught:
        await service.create(ACTOR, payload(period_from=2025, supersedes_rule_id=old["id"]))
    assert caught.value.code == "rule_overlap"


async def test_period_to_before_period_from_is_invalid(service):
    with pytest.raises(InvalidInput):
        await service.create(ACTOR, payload(period_from=2026, period_to=2025))


async def test_confirm_with_stale_updated_at(service, store):
    created = await service.create(ACTOR, payload())
    stale = datetime.fromisoformat(created["updated_at"]) - timedelta(seconds=1)
    with pytest.raises(Conflict) as caught:
        await service.confirm(ACTOR, created["id"], stale, None)
    assert caught.value.code == "stale_rule" and len(store["audit"]) == 1


async def test_confirm_reactivates_and_repoints(service, store):
    created = await service.create(ACTOR, payload())
    flagged = await service.flag(ACTOR, created["id"], "Luật sửa")
    assert flagged["status"] == "needs_reverification" and flagged["review_reason"] == "Luật sửa"
    store["chunks"] = [{**store["chunks"][0], "id": "chunk-9", "version_id": "ver-2"}]
    store["documents"][DOC]["active_version_id"] = "ver-2"
    confirmed = await service.confirm(ACTOR, created["id"], datetime.fromisoformat(flagged["updated_at"]), "Đã xem")
    assert confirmed["status"] == "active" and confirmed["review_reason"] is None
    assert confirmed["chunk_id"] == "chunk-9" and confirmed["verified_version_id"] == "ver-2"
    assert [a["action"] for a in store["audit"]] == ["create", "flag", "confirm"]
    assert store["audit"][2]["before"]["status"] == "needs_reverification"
    assert store["audit"][2]["after"]["status"] == "active" and store["audit"][2]["reason"] == "Đã xem"


async def test_confirm_quote_missing_is_conflict(service, store):
    created = await service.create(ACTOR, payload())
    store["chunks"] = []
    with pytest.raises(Conflict) as caught:
        await service.confirm(ACTOR, created["id"], datetime.fromisoformat(created["updated_at"]), None)
    assert caught.value.code == "quote_not_found"


async def test_confirm_quote_ambiguous_is_conflict(service, store):
    created = await service.create(ACTOR, payload())
    store["chunks"].append({**store["chunks"][0], "id": "chunk-2"})
    with pytest.raises(Conflict) as caught:
        await service.confirm(ACTOR, created["id"], datetime.fromisoformat(created["updated_at"]), None)
    assert caught.value.code == "quote_ambiguous"


async def test_confirm_unknown_rule_is_not_found(service):
    with pytest.raises(NotFound):
        await service.confirm(ACTOR, "missing", datetime.now(UTC), None)


async def test_retire_twice_is_invalid_state(service, store):
    created = await service.create(ACTOR, payload())
    retired = await service.retire(ACTOR, created["id"], "Hết dùng")
    assert retired["status"] == "retired" and retired["review_reason"] == "Hết dùng"
    with pytest.raises(Conflict) as caught:
        await service.retire(ACTOR, created["id"], "Lần hai")
    assert caught.value.code == "invalid_state"
    for action in (service.flag(ACTOR, created["id"], "x"),
                   service.confirm(ACTOR, created["id"], datetime.fromisoformat(retired["updated_at"]), None)):
        with pytest.raises(Conflict) as caught:
            await action
        assert caught.value.code == "invalid_state"
    assert [a["action"] for a in store["audit"]] == ["create", "retire"]
    assert store["audit"][1]["before"]["status"] == "active" and store["audit"][1]["after"]["status"] == "retired"


async def test_retired_row_does_not_block_a_new_one(service, store):
    created = await service.create(ACTOR, payload())
    await service.retire(ACTOR, created["id"], "Sai")
    again = await service.create(ACTOR, payload())
    assert again["id"] != created["id"]


async def test_list_and_detail(service, store):
    created = await service.create(ACTOR, payload())
    assert [r["id"] for r in await service.list_rules(None, None)] == [created["id"]]
    assert await service.list_rules("retired", None) == []
    assert (await service.rule(created["id"]))["id"] == created["id"]
    with pytest.raises(NotFound):
        await service.rule("missing")


# ---- final review I2: value, unit and tier thresholds must agree with the key and the quote
TIER_QUOTE = ("Thuế suất 17% áp dụng đối với doanh nghiệp có tổng doanh thu năm từ trên 03 tỷ đồng "
              "đến không quá 50 tỷ đồng")
TIER_CONDITIONS = {"revenue_min_exclusive": "3000000000", "revenue_max": "50000000000",
                   "revenue_period": "prior_year", "not_for": ["related_party"]}


def with_chunk(store, content: str) -> None:
    store["chunks"] = [{**store["chunks"][0], "content": content}]


@pytest.mark.parametrize(
    "changes",
    [
        dict(value=Decimal("0.25")),                       # 25% is not in the quote
        dict(value=Decimal("20")),                         # a percent written as 20, not a fraction
        dict(value=Decimal("0")),
        dict(value=Decimal("1")),
        dict(value=None),                                  # a rate row without a value
        dict(unit="none", value=None),                     # cit.rate.* must have unit rate
        dict(unit="vnd"),
        dict(rule_key="cit.formula.taxable_income_times_rate"),   # other CIT keys must have unit none
        dict(rule_key="cit.formula.taxable_income_times_rate", unit="none", value=Decimal("0.20")),
        dict(rule_key="cit.revenue_basis.prior_year", unit="vnd", value=None),
    ],
)
async def test_value_and_unit_must_fit_the_key_and_quote(service, store, changes):
    with pytest.raises(InvalidInput) as caught:
        await service.create(ACTOR, payload(**changes))
    assert caught.value.code == "invalid_input" and store["audit"] == [] and store["rules"] == {}


async def test_none_unit_key_without_value_is_accepted(service, store):
    created = await service.create(ACTOR, payload(rule_key="cit.formula.taxable_income_times_rate", unit="none",
                                                  value=None, conditions={}))
    assert created["value"] is None and created["unit"] == "none"


async def test_tier_thresholds_must_be_in_the_quote(service, store):
    with_chunk(store, TIER_QUOTE)
    tier = dict(rule_key="cit.rate.tier_17", value=Decimal("0.17"), source_quote=TIER_QUOTE)
    created = await service.create(ACTOR, payload(**tier, conditions=TIER_CONDITIONS))
    assert created["conditions"]["revenue_max"] == "50000000000"
    for wrong in ({**TIER_CONDITIONS, "revenue_max": "60000000000"},
                  {**TIER_CONDITIONS, "revenue_min_exclusive": "4000000000"}):
        with pytest.raises(InvalidInput) as caught:
            await service.create(ACTOR, payload(**tier, conditions=wrong, period_from=2030))
        assert caught.value.code == "invalid_input"
    assert len(store["audit"]) == 1
