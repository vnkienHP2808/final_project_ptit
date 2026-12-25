"""Bounded, source-attributed conversation state; assistant prose is never a fact source."""

import hashlib
import re
import unicodedata
from difflib import get_close_matches

from app.modules.tax_qa.domain.attachments import file_quotes
from app.modules.tax_qa.domain.task_context import (
    CLOSING_STATUSES,
    open_requests,
    pending_field,
    resolve_task,
    task_for_turn,
)

DEPENDENT = {"follow_up", "clarification", "correction", "summary"}  # modes that continue named earlier turns


def conversation_view(state: dict) -> dict:
    previous = state.get("conversation_memory") or {}
    requests = {r["turn_id"]: dict(r) for r in previous.get("requests", [])}
    current = None
    for index, message in enumerate(state.get("history", [])):
        if message.get("role") == "user":
            current = str(message.get("message_id") or f"history-{index}")
            requests[current] = {**requests.get(current, {}), "turn_id": current, "question": message["content"]}
        elif current and message.get("role") in {"assistant", "expert"}:
            saved = message.get("conversation_state") or {}
            saved_request = next((r for r in saved.get("requests", []) if r["turn_id"] == current), {})
            if saved_request.get("task"):
                requests[current]["task"] = saved_request["task"]
            if saved_request.get("request_units"):
                requests[current]["request_units"] = saved_request["request_units"]
            if saved_request.get("status"):
                # Each reply saved its own outcome; a later memory may not reach back to this turn.
                requests[current]["status"] = saved_request["status"]
            if saved_request.get("cancelled_turn_ids"):
                requests[current]["cancelled_turn_ids"] = saved_request["cancelled_turn_ids"]
            if saved_request.get("fact_ids"):
                requests[current]["fact_ids"] = saved_request["fact_ids"]
            if not saved_request.get("task") and saved.get("product_selection"):
                # Compatibility with already saved chats; never mine assistant prose for entities.
                requests[current]["task"] = task_for_turn(current,
                    saved["product_selection"].get("products", []), {},
                    {"clarification_field": pending_field(message)})
            elif not saved_request.get("task") and pending_field(message):
                requests[current]["task"] = {"root_turn_ids": [current], "entity_refs": [],
                                               "pending_field": pending_field(message)}
            requests[current]["citation_ids"] = list(dict.fromkeys(
                c["chunk_id"] for c in message.get("citations", []) if c.get("chunk_id")
            ))[:8]
            requests[current]["clarification"] = message.get("clarification")
    return {"version": 1, "facts": list(previous.get("facts", []))[-48:],
            "requests": list(requests.values())[-16:]}


def fact_aliases(view: dict) -> dict[str, str]:
    """Short, positional names for the saved facts. The model copies "F3" reliably; a 20-character hash it
    mistypes or invents (live 27–28/10), failing the whole rewrite. Same view, same mapping, every time."""
    return {f"F{i}": fact["fact_id"] for i, fact in enumerate(view["facts"], start=1)}


def prompt_memory(state: dict) -> dict:
    """The conversation view shown to the model, with fact IDs (and links between facts) as aliases, and the
    requests still owed an answer listed explicitly instead of left for the model to infer from statuses."""
    view = conversation_view(state)
    by_hash = {value: alias for alias, value in fact_aliases(view).items()}
    facts = [{**fact, "fact_id": by_hash[fact["fact_id"]],
              "superseded_by": by_hash.get(fact.get("superseded_by"), fact.get("superseded_by")),
              "replaces_fact_ids": [by_hash.get(r, r) for r in fact.get("replaces_fact_ids", [])]}
             for fact in view["facts"]]
    questions = {r["turn_id"]: r["question"] for r in view["requests"]}
    pending = [{**entry, "question": questions.get(entry["turn_id"], "")[:300]}
               for entry in open_requests(view["requests"])]
    return {**view, "facts": facts, "open_requests": pending}


FAILED_REPLY = "[Lượt này chưa trả lời được ({status}); yêu cầu của người dùng vẫn đang mở.]"


def with_failed_replies_marked(history: list[dict]) -> list[dict]:
    """A failed reply is replaced in what the models read, as regenerating replaces it for a chat user: its
    apology otherwise reads as the last word on the request, so the next message looks like new work (live
    28/10). The USER turn stays, so its facts and its request remain available."""
    marked, question_id = [], None
    for message in history:
        if message.get("role") == "user":
            question_id = message.get("message_id")
        elif message.get("role") == "assistant" and not message.get("clarification"):
            saved = (message.get("conversation_state") or {}).get("requests", [])
            status = next((r.get("status") for r in saved if r.get("turn_id") == question_id), None)
            if status and status not in CLOSING_STATUSES and status != "needs_clarification":
                message = {**message, "content": FAILED_REPLY.format(status=status)}
        marked.append(message)
    return marked


def validated_cancellation(state: dict, plan: dict) -> list[str]:
    """Open requests the current USER turn explicitly abandons. Like a fact, a cancel needs its words quoted
    from the current turn, and it can only name a request that is still open; changing topic is not a cancel."""
    cancelled = list(dict.fromkeys(plan.get("cancelled_turn_ids") or []))
    quote = (plan.get("cancel_quote") or "").strip()
    if plan["mode"] == "cancel" and not cancelled:
        raise ValueError("mode=cancel must name the open request(s) being cancelled in cancelled_turn_ids")
    if not cancelled:
        if quote:
            raise ValueError("cancel_quote without cancelled_turn_ids: name the cancelled open request "
                             "or leave both empty")
        return []
    if quote not in state["question"] or not quote:
        raise ValueError("cancel_quote must be verbatim words of the current USER turn that abandon the request")
    open_ids = {e["turn_id"] for e in open_requests(conversation_view(state)["requests"])}
    if unknown := [t for t in cancelled if t not in open_ids]:
        raise ValueError("Only an open request (CONVERSATION_MEMORY.open_requests) can be cancelled: "
                         + ", ".join(unknown)[:200])
    related = set(plan["related_turn_ids"])
    if plan["mode"] == "cancel" and not related <= set(cancelled):
        raise ValueError("A cancel-only turn relates only to the requests it cancels")
    if plan["mode"] != "cancel" and related & set(cancelled):
        raise ValueError("A cancelled request cannot also be continued in the same turn")
    return cancelled


_CANCEL_WORDS = re.compile(
    r"(?<!\w)(?:bỏ|thôi|dừng|ngừng|ngưng|hủy|huỷ|khỏi|đừng|(?:không|ko|k|hông|chẳng) (?:cần|muốn|hỏi)|"
    r"thoi|huy|bo qua|(?:khong|ko|k) can|cancel|stop|skip)(?!\w)", re.IGNORECASE)


def says_cancel(quote: str) -> bool:
    """The quoted words give something up. Being verbatim is not enough: on 25/12 "tôi ngu ko" was quoted as a cancel
    and two open requests were closed."""
    return bool(_CANCEL_WORDS.search(unicodedata.normalize("NFC", quote or "")))


def cancellation_answer(state: dict, cancelled: list[str]) -> str:
    """A fixed confirmation (Rasa: "Okay, stopping <flow>"): the user sees exactly which request was dropped."""
    questions = {r["turn_id"]: r["question"] for r in conversation_view(state)["requests"]}
    names = "; ".join(f"\"{' '.join(questions.get(t, '').split())[:160]}\"" for t in cancelled)
    return f"Em đã dừng yêu cầu: {names}. Khi cần, anh/chị cứ hỏi lại hoặc hỏi việc khác."


_SENTENCE_END = re.compile(r"[.!?;\n]")
_YEAR_WORD = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


def year_said_before(text: str, quote: str, period: str) -> bool:
    """The period is the year said last before the quote in its sentence ("DT 2026 14 tỷ, chi phí 12 tỷ": the costs
    are 2026's; CIT_TWO_TURN_20261122 lost them because the quote alone shows no year). Only a year, never a
    relative period, and never a year said after the figure or in another sentence."""
    at = text.find(quote)
    if at < 0:
        return False
    head = _SENTENCE_END.split(text[:at])[-1]
    years = _YEAR_WORD.findall(head)
    return bool(years) and _YEAR_WORD.findall(period) == [years[-1]]


def copied_turn_id(turn_id: str, known: dict) -> str:
    """The turn a 36-character id copied with a slip of one or two characters means; any other id stays as written.
    Two turns' random ids never come this close. The quote is still checked against that turn's words."""
    close = get_close_matches(turn_id, known, n=2, cutoff=0.94) if turn_id not in known else []
    return close[0] if len(close) == 1 else turn_id



def verbatim_span(text: str, quote: str) -> str | None:
    """The span of `text` that `quote` copies, spaces and line breaks aside; None when the words are not there."""
    if quote in text:
        return quote
    words = quote.split()
    if not words:
        return None
    match = re.search(r"\s+".join(map(re.escape, words)), text)
    return match.group(0) if match else None

def resolve_conversation(state: dict, plan: dict) -> dict:
    """Validate provenance and corrections before any facts or source IDs are reused."""
    view = conversation_view(state)
    aliases = fact_aliases(view)
    plan = {**plan, "fact_ids": [aliases.get(f, f) for f in plan["fact_ids"]],
            "facts": [{**p, "replaces_fact_ids": [aliases.get(r, r) for r in p["replaces_fact_ids"]]}
                      for p in plan["facts"]]}
    prior = {r["turn_id"]: r for r in view["requests"]}
    current_id = state["current_turn_id"]
    sources = {key: r["question"] for key, r in prior.items()}
    sources[current_id] = state["question"]
    related = list(dict.fromkeys(plan["related_turn_ids"]))
    if any(key not in prior for key in related):
        raise ValueError("Related turns must reference supplied user turn IDs")
    mode = plan["mode"]
    if mode == "new_topic" and related:
        raise ValueError("A new topic cannot inherit a previous request or its evidence")
    if mode in DEPENDENT and not related:
        raise ValueError("A dependent request must identify its source turns")
    cancelled = validated_cancellation(state, plan)
    task = resolve_task(state, plan, view["requests"])
    # The task's own chain counts as related: continuing a request (e.g. re-sending one that failed) keeps the
    # turns it was built on. Live 28/10 a re-sent follow-up named only itself and lost its parent's facts.
    task_turns = {current_id, *related, *task.get("root_turn_ids", []), *task.get("pending_request_turn_ids", [])}
    # Every turn built on the same root request is the same task, named or not (live 23/12: the turn that gave
    # "doanh thu năm 2025: 7 tỷ" for the quarter's taxes was left out of related_turn_ids, and selecting its facts
    # failed the rewrite).
    roots = set(task.get("root_turn_ids", []))
    task_turns |= {r["turn_id"] for r in view["requests"]
                   if roots & set((r.get("task") or {}).get("root_turn_ids", []))}
    facts = {f["fact_id"]: dict(f) for f in view["facts"]}
    proposed_ids, ignored_facts = set(), []
    profile = [v for v in (state.get("company_context") or {}).values() if isinstance(v, str)]
    # the rewrite reads the beginning of each attached file, as written and as cleaned for quoting
    attached = [text for f in state.get("attached_files") or []
                for text in (f["content"], "\n".join(file_quotes(f["content"])))]
    for proposal in plan["facts"]:
        # live 01/12 (CHAT_FILES_20261130 run 2 case 2): the id lost its last character, the repair call copied it
        # wrong again, and the turn ended as context_resolution_unavailable
        proposal = {**proposal, "source_turn_id": copied_turn_id(proposal["source_turn_id"], sources)}
        source_id, quote = proposal["source_turn_id"], proposal["quote"]
        located = verbatim_span(sources[source_id], quote) if source_id in sources and quote.strip() else None
        if located is not None:
            # live 23/12: the user typed "quý 4/2026:  100 triệu" (two spaces), the rewrite quoted one space twice
            # and the turn ended as context_resolution_unavailable. The saved quote is the user's own text.
            quote = located
            proposal = {**proposal, "quote": quote}
        # Name the fact in every error: the schema repair sees only this message, and live 28/10 a repair failed
        # on "period must be within its quote" with no way to tell which of several facts was wrong.
        which = (f" (field={proposal['field']}, period={proposal['period']!r}, quote={quote[:80]!r}, "
                 f"source_turn_id={source_id[:40]})")
        if located is None:
            if quote.strip() and any(quote in v for v in profile):
                # The company profile reaches every step already: a fact quoted from it is not saved, and the turn
                # goes on (13/11 retail_040 failed on the profile's industry quoted as a user fact).
                ignored_facts.append({"field": proposal["field"], "period": proposal["period"][:40],
                                      "quote": quote[:80], "reason": "quote from company profile"})
                continue
            if quote.strip() and any(quote in v for v in attached):
                # Likewise a fact quoted from an attached file: the file reaches the answer as an F source already
                # (live 01/12 CHAT_FILES_20261130 case 12 failed as context_resolution_unavailable on one).
                ignored_facts.append({"field": proposal["field"], "period": proposal["period"][:40],
                                      "quote": quote[:80], "reason": "quote from attached file"})
                continue
            # Words no user turn says (live 23/12: "BHXH ... như trong hệ thống" quoted with the amount the assistant
            # had shown) are not saved, and the turn goes on: the user's own words still reach the answer verbatim
            # (FACT_SOURCES). Failing here failed the rewrite and its repair, and the whole turn with them.
            ignored_facts.append({"field": proposal["field"], "period": proposal["period"][:40],
                                  "quote": quote[:80], "reason": "quote not in a user turn"})
            continue
        if source_id not in task_turns:
            raise ValueError("Facts must belong to the current or explicitly related task" + which)
        replaced = proposal["replaces_fact_ids"]
        if proposal["period"] and proposal["period"] not in quote and not year_said_before(
                sources[source_id], quote, proposal["period"]):
            if not replaced:
                # A new fact whose period its quote does not show is not saved, and the turn goes on: the user's
                # words stay available verbatim (FACT_SOURCES), so nothing is lost but an unproven label. Live
                # 28/10 one such side fact failed the whole rewrite three times.
                ignored_facts.append({"field": proposal["field"], "period": proposal["period"][:40],
                                      "quote": quote[:80], "reason": "period not within quote"})
                continue
            raise ValueError("Fact period must be verbatim within its quote: widen the quote to include the "
                             "period words, or leave period empty" + which)
        # A slot reply replaces a value it was asked for too (live 23/12: "chi phí được trừ ... như bạn tính bên trên",
        # then "100 triệu" when the assistant asked for the figure); a follow-up "nếu ... thì sao" never does.
        if replaced and (mode not in {"correction", "clarification"} or source_id != current_id):
            raise ValueError("Only an explicit current-turn correction or clarification can supersede facts" + which)
        for old_id in replaced:
            old = facts.get(old_id)
            if not old or old["field"] != proposal["field"] or old["period"] != proposal["period"]:
                raise ValueError("Corrections must target the same fact field and period" + which)
        identity = hashlib.sha256(f"{source_id}|{proposal['field']}|{quote}".encode()).hexdigest()[:20]
        if facts.get(identity, {}).get("superseded_by"):
            raise ValueError("A superseded fact cannot be revived by rereading an old turn")
        proposed_ids.add(identity)
        for old_id in replaced:
            facts[old_id]["superseded_by"] = identity
        facts[identity] = {**proposal, "fact_id": identity, "superseded_by": None}
    selected_facts = list(dict.fromkeys(plan["fact_ids"]))
    # An ID that matches no saved fact (a mistyped hash, or one invented for a fact proposed in this turn) points
    # at nothing, so it cannot carry an old value forward: drop it and keep the turn. Live 27–28/10 such an ID
    # failed the rewrite twice and ended the turn as context_resolution_unavailable.
    ignored_fact_ids = [f for f in selected_facts if f not in facts]
    selected_facts = [f for f in selected_facts if f in facts]
    if any(facts[f].get("superseded_by") for f in selected_facts):
        raise ValueError("Selected facts must exist and must not have been superseded")
    if any(facts[f]["source_turn_id"] not in task_turns for f in selected_facts):
        raise ValueError("Selected facts must belong to the current or explicitly related task")
    other_product_turns: set[str] = set()
    if state.get("selected_products"):
        current_entities = {(r["kind"], r["id"]) for r in task["entity_refs"]}
        other_product_turns = {r["turn_id"] for r in view["requests"]
            if r.get("task", {}).get("entity_refs") and
            {(ref["kind"], ref["id"]) for ref in r["task"]["entity_refs"]} != current_entities}

    def other_products(f: dict) -> bool:
        return (f["source_turn_id"] in other_product_turns
                and f["field"] in {"product_form", "product_composition", "purpose", "other"})

    if any(other_products(f) for f in facts.values() if f["fact_id"] in set(selected_facts) | proposed_ids):
        raise ValueError("A changed product cannot inherit facts from another product task")
    # A dependent turn keeps the facts its related turns were answered with; the model's fact_ids add to them.
    # Live 12/11 (accounting turn 09) the rewrite related the turn to turn 08 but listed no fact_ids, and the
    # revenue turn 08 had used was lost. A correction supersedes a fact; a new topic relates to no turn.
    inherited = {i for key in related for i in prior[key].get("fact_ids", [])} if mode in DEPENDENT else set()
    inherited = {i for i in inherited if i in facts and not other_products(facts[i])}
    # Fresh facts are available immediately, without asking the model to invent their generated IDs.
    active = [f for f in facts.values() if not f.get("superseded_by") and
              (f["fact_id"] in selected_facts or f["fact_id"] in proposed_ids or f["fact_id"] in inherited)]
    evidence_ids = list(dict.fromkeys(c for key in related for c in prior[key].get("citation_ids", [])))[:12]
    inherited_date, ignored_date = None, None
    date_source = plan["inherit_date_from"]
    if date_source:
        # Only an explicitly dated related turn lends its date. Any other is dropped and the turn keeps its own date:
        # live 16/11 the rewrite named an undated turn, the schema repair hit a provider error, and the whole answer
        # fell back to a general one without its figures. Dropping it costs nothing the turn did not already have.
        if date_source not in related:
            ignored_date = {"turn_id": date_source[:40], "reason": "not a related turn"}
        elif not prior[date_source].get("date_supplied"):
            ignored_date = {"turn_id": date_source[:40], "reason": "related turn has no explicit date"}
        else:
            inherited_date = prior[date_source].get("on_date")
    return {"mode": mode, "related_turn_ids": related, "active_facts": active,
            "memory_chunk_ids": evidence_ids if mode not in {"new_topic", "cancel"} else [],
            "facts": list(facts.values())[-48:], "requests": view["requests"],
            "inherited_date": inherited_date, "tax_type": plan["tax_type"], "task": task,
            "ignored_fact_ids": ignored_fact_ids, "ignored_facts": ignored_facts, "cancelled_turn_ids": cancelled,
            "ignored_date_from": ignored_date}


def completed_memory(state: dict, result: dict) -> dict:
    from app.modules.tax_qa.domain.applicability import unit_accounting_choice

    decision = state.get("conversation_resolution") or {}
    previous = conversation_view(state)
    request = {"turn_id": state["current_turn_id"], "question": state["question"],
               "resolved_question": state.get("rewritten_query"), "status": result.get("status"),
               "tax_type": state.get("tax_type"), "on_date": state["on_date"].isoformat(),
               "date_supplied": bool(state.get("date_supplied") or decision.get("inherited_date")),
               "clarification": result.get("clarification"),
               "task": task_for_turn(state["current_turn_id"], state.get("selected_products", []), decision, result,
                                     [u["source_turn_id"] for u in state.get("request_units", [])
                                      if u.get("source_turn_id")]),
               "request_units": [{k: u[k] for k in ("unit_id", "request_quote", "source_turn_id",
                                  "application_intent") if k in u} for u in state.get("request_units", [])][:4],
               "citation_ids": list(dict.fromkeys(c["chunk_id"] for c in result.get("citations", [])))[:8]
               if result.get("status") == "answered" else [],
               # the facts this turn was answered with, inherited by a later turn that continues it
               "fact_ids": [f["fact_id"] for f in decision.get("active_facts", [])][:12]}
    if decision.get("cancelled_turn_ids"):
        request["cancelled_turn_ids"] = decision["cancelled_turn_ids"][:8]
    if choice := unit_accounting_choice(state):
        request["confirmed_fields"] = {"unit_accounting": choice}
    return {"version": 1, "facts": decision.get("facts", previous["facts"]),
            "requests": [*[r for r in decision.get("requests", previous["requests"])
                           if r["turn_id"] != state["current_turn_id"]], request][-16:]}
