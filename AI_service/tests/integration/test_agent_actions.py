"""The agent_actions store (spec 2026-11-21-agent-confirmed-actions §3.4, §3.5, §5)."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.config import get_settings
from app.infrastructure.persistence.agent_action_repository import SqlAlchemyAgentActions
from app.infrastructure.persistence.chat_repository import (
    SqlAlchemyChatRepository,
    get_or_create_session,
    messages_with_citations,
    save_exchange,
)
from app.infrastructure.persistence.models import AgentAction
from app.modules.tax_qa.domain.actions import PRODUCT_KIND, ActionNotFound, ActionRefused

pytestmark = pytest.mark.integration
OWNER = 7


def draft(session_id, label="A1", after=4, turn="11111111-1111-1111-1111-111111111111"):
    return {"session_id": session_id, "turn_id": turn, "user_id": OWNER, "label": label, "kind": PRODUCT_KIND,
            "target": {"product_id": 12, "product_name": "Trà xanh 500ml"},
            "before": {"tax_category_id": 3, "label": "GTGT 8%"},
            "after": {"tax_category_id": after, "label": f"GTGT {after}"}, "evidence": []}


@pytest.fixture
async def store(session_factory):
    async with session_factory() as db:
        await get_or_create_session(db, "act-1", OWNER, {}, "Câu hỏi")
        await db.commit()
    return SqlAlchemyAgentActions(session_factory, get_settings())


async def age(session_factory, action_id, **columns):
    async with session_factory() as db:
        await db.execute(update(AgentAction).where(AgentAction.id == action_id).values(**columns))
        await db.commit()


async def test_a_proposal_is_claimed_once_applied_then_undone(store):
    row = await store.propose(draft("act-1"))
    assert row["status"] == "proposed" and row["expires_at"] > datetime.now(UTC) + timedelta(minutes=29)
    claim = await store.claim(row["id"], OWNER, ["ACCOUNTANT"], "apply")
    assert claim["before"]["tax_category_id"] == 3 and claim["after"]["tax_category_id"] == 4
    card = await store.report(row["id"], claim["claim_token"], "applied", None)
    assert card["status"] == "applied" and card["undo_until"] is not None
    assert (await store.report(row["id"], claim["claim_token"], "applied", None))["status"] == "applied"  # retry
    undo = await store.claim(row["id"], OWNER, ["OWNER"], "undo")
    assert (await store.report(row["id"], undo["claim_token"], "undone", None))["status"] == "undone"


async def test_two_claims_at_once_give_one_token(store):
    row = await store.propose(draft("act-1"))
    results = await asyncio.gather(*(store.claim(row["id"], OWNER, ["OWNER"], "apply") for _ in range(2)),
                                   return_exceptions=True)
    assert sum(isinstance(r, dict) for r in results) == 1
    assert [r.code for r in results if isinstance(r, ActionRefused)] == ["not_open"]


async def test_someone_else_gets_not_found_and_a_role_without_right_is_refused(store):
    row = await store.propose(draft("act-1"))
    with pytest.raises(ActionNotFound):
        await store.claim(row["id"], 99, ["OWNER"], "apply")
    with pytest.raises(ActionNotFound):
        await store.card(row["id"], 99)
    with pytest.raises(ActionRefused) as refused:
        await store.claim(row["id"], OWNER, ["WAREHOUSE_STAFF"], "apply")
    assert refused.value.code == "role_forbidden"


async def test_an_expired_proposal_cannot_be_claimed_and_reads_expired(store, session_factory):
    row = await store.propose(draft("act-1"))
    await age(session_factory, row["id"], expires_at=datetime.now(UTC) - timedelta(seconds=1))
    assert (await store.card(row["id"], OWNER))["status"] == "expired"
    with pytest.raises(ActionRefused) as refused:
        await store.claim(row["id"], OWNER, ["OWNER"], "apply")
    assert refused.value.code == "expired"


async def test_a_claim_held_past_its_lease_can_be_taken_again_even_after_expiry(store, session_factory):
    row = await store.propose(draft("act-1"))
    first = await store.claim(row["id"], OWNER, ["OWNER"], "apply")
    with pytest.raises(ActionRefused):
        await store.claim(row["id"], OWNER, ["OWNER"], "apply")  # still held
    await age(session_factory, row["id"], claimed_at=datetime.now(UTC) - timedelta(minutes=5),
              expires_at=datetime.now(UTC) - timedelta(minutes=1))
    second = await store.claim(row["id"], OWNER, ["OWNER"], "apply")
    assert second["claim_token"] != first["claim_token"]
    with pytest.raises(ActionRefused) as stale_token:
        await store.report(row["id"], first["claim_token"], "applied", None)
    assert stale_token.value.code == "claim_mismatch"


async def test_undo_is_refused_after_its_window_and_a_stale_undo_stays_applied(store, session_factory):
    row = await store.propose(draft("act-1"))
    claim = await store.claim(row["id"], OWNER, ["OWNER"], "apply")
    await store.report(row["id"], claim["claim_token"], "applied", None)
    undo = await store.claim(row["id"], OWNER, ["OWNER"], "undo")
    card = await store.report(row["id"], undo["claim_token"], "undo_stale", "Loại thuế hiện là GTGT 5%")
    assert card["status"] == "applied" and card["result_detail"] == "Loại thuế hiện là GTGT 5%"
    await age(session_factory, row["id"], undo_until=datetime.now(UTC) - timedelta(seconds=1))
    with pytest.raises(ActionRefused) as refused:
        await store.claim(row["id"], OWNER, ["OWNER"], "undo")
    assert refused.value.code == "undo_expired"


async def test_a_new_proposal_for_the_same_product_supersedes_the_open_one(store):
    old = await store.propose(draft("act-1", turn="11111111-1111-1111-1111-111111111111"))
    new = await store.propose(draft("act-1", after=5, turn="22222222-2222-2222-2222-222222222222"))
    assert (await store.card(old["id"], OWNER))["status"] == "superseded"
    assert (await store.card(new["id"], OWNER))["status"] == "proposed"


async def test_dismiss_closes_only_an_open_proposal(store):
    row = await store.propose(draft("act-1"))
    assert (await store.dismiss(row["id"], OWNER))["status"] == "dismissed"
    with pytest.raises(ActionRefused):
        await store.dismiss(row["id"], OWNER)


async def test_deleting_the_conversation_deletes_its_proposals(store, session_factory):
    row = await store.propose(draft("act-1"))
    async with session_factory() as db:
        assert await SqlAlchemyChatRepository(db).delete_session("act-1", datetime.now(UTC))
        await db.commit()
        assert await db.scalar(select(AgentAction).where(AgentAction.id == row["id"])) is None


TURN = "11111111-1111-1111-1111-111111111111"


async def test_the_shown_cards_join_the_reply_and_come_back_with_their_current_status(store, session_factory):
    row = await store.propose(draft("act-1", turn=TURN))
    card = {"id": row["id"]}
    async with session_factory() as db:
        await save_exchange(db, "act-1", "Đổi thuế giúp tôi", {"answer": "Đã tạo đề xuất A1", "actions": [card],
                                                              "_user_message_id": TURN})
        await db.commit()
    claim = await store.claim(row["id"], OWNER, ["OWNER"], "apply")
    await store.report(row["id"], claim["claim_token"], "applied", None)
    async with session_factory() as db:
        messages = await messages_with_citations(db, "act-1")
    [reply] = [m for m in messages if m["role"] == "assistant"]
    assert [a["status"] for a in reply["actions"]] == ["applied"]


async def test_proposals_of_a_turn_that_showed_no_card_are_dismissed(store, session_factory):
    row = await store.propose(draft("act-1", turn=TURN))
    async with session_factory() as db:
        await save_exchange(db, "act-1", "Đổi thuế giúp tôi", {"answer": "Lỗi", "status": "error",
                                                              "_user_message_id": TURN})
        await db.commit()
    card = await store.card(row["id"], OWNER)
    assert card["status"] == "dismissed" and card["result_detail"] == "answer_failed"
