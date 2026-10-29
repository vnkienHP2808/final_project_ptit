"""Conservative tripwires for applying a source to a person without decisive user facts.

These do not encode tax rates or decide the legal branch. They detect two explicit source conditions:
recipient type and an exception based on asset use. Only direct personal conclusions are gated;
general rules and explicit conditional explanations remain available.
"""

import re
from dataclasses import dataclass

from app.modules.tax_qa.domain.citations import normalize, split_claims
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.evidence import item_citations

PERSONAL = re.compile(r"\b(?:bạn|anh/chị|như vậy|do đó|vì vậy)\b|\bcủa (?:tôi|mình|chúng tôi)\b", re.I)
HOUSEHOLD = re.compile(r"hộ kinh doanh|cá nhân kinh doanh", re.I)
CORPORATE = re.compile(r"doanh nghiệp|công ty|tổ chức kinh tế", re.I)
ASSET = re.compile(r"\b(?:xe|ô tô|tài sản|hàng hóa|hàng hoá)\b", re.I)
USE_EXCEPTION = re.compile(r"\b(?:trừ|ngoại lệ|không áp dụng)\b", re.I)
UNCERTAIN = re.compile(r"\b(?:nếu|giả sử|không rõ|chưa rõ|không biết|hay là|hoặc là)\b", re.I)
UNIT_ACCOUNTING = re.compile(r"hạch toán\s+(phụ thuộc|độc lập)", re.I)
UNIT_CLASSIFICATION = re.compile(
    r"(?:địa điểm(?: kinh doanh)?|chi nhánh|cửa hàng).{0,30}?\blà\s+(?:cơ sở\s+)?hạch toán\s+(phụ thuộc|độc lập)", re.I)


@dataclass(frozen=True)
class ApplicabilityRisk:
    claim_id: int
    label: str
    quote: str
    field: str
    mismatch: bool = False


def user_texts(state: dict) -> list[str]:
    return [
        *(m.get("content", "") for m in state.get("history", []) if m.get("role") == "user"),
        state.get("question", ""),
    ]


def explicit_business_type_choice(text: str) -> str | None:
    """Parse a whole slot answer, not a question about a business or tax intent."""
    if re.fullmatch(
        r"\s*(?:(?:cho|là|mình là|tôi là|bên tôi là)\s+)?"
        r"(?:doanh nghiệp|công ty|hộ kinh doanh|cá nhân kinh doanh)\s*[.!]?\s*",
        text,
        re.I,
    ):
        return "household" if HOUSEHOLD.search(text) else "corporate"
    return None


def business_type(state: dict) -> str | None:
    """An explicit latest user statement can refine the saved company profile; assistant text cannot."""
    profile = (state.get("company_context") or {}).get("business_type") or ""
    result = (
        "household"
        if HOUSEHOLD.search(profile) or profile.lower() == "household"
        else "corporate"
        if CORPORATE.search(profile) or profile.lower() == "corporate"
        else None
    )
    pending_type = False
    pending_seller = False
    messages = [*state.get("history", []), {"role": "user", "content": state.get("question", "")}]
    for message in messages:
        text = message.get("content", "")
        if message.get("role") != "user":
            if message.get("role") == "assistant":
                pending_type = clarification_for("business_type") in text
                pending_seller = any(clarification_for(field) in text for field in ("seller_type", "seller_invoice"))
            continue
        if pending_seller:
            pending_seller = False
            # A short answer about the supplier must not rewrite the user's own
            # company profile. An explicit "công ty tôi..." statement still can.
            if not re.search(r"\b(?:tôi|mình|chúng tôi|bên tôi)\b", text, re.I):
                continue
        # Only accept an explicit choice in response to the pending field. This is
        # slot validation, not a classifier for general conversation or tax intent.
        if pending_type and (choice := explicit_business_type_choice(text)):
            result = choice
        pending_type = False
        if UNCERTAIN.search(text):
            continue
        household = re.search(
            r"(?:^|\b(?:tôi|chúng tôi|bên mình|bên tôi)\s+(?:là|đăng ký(?: là)?))\s*"
            r"(?:hộ kinh doanh|cá nhân kinh doanh)\b|\bhộ kinh doanh (?:của )?(?:tôi|mình)\b",
            text,
            re.I,
        )
        corporate = re.search(
            r"\b(?:công ty|doanh nghiệp) (?:của )?(?:tôi|mình|chúng tôi)\b|"
            r"\b(?:tôi|chúng tôi|bên tôi)\s+là\s+(?:công ty|doanh nghiệp)\b",
            text,
            re.I,
        )
        if bool(household) != bool(corporate):
            result = "household" if household else "corporate"
    return result


def has_asset_use(state: dict) -> bool:
    for text in user_texts(state):
        for sentence in re.split(r"[.!;\n]", text):
            if UNCERTAIN.search(sentence):
                continue
            if re.search(r"\b(?:không|chưa)(?:\s+\w+){0,2}\s+(?:sử dụng|dùng|phục vụ)\b", sentence, re.I):
                continue
            match = re.search(
                r"(?:xe|ô tô|tài sản|hàng hóa|hàng hoá).{0,50}?"
                r"(?<!không )(?:sử dụng|dùng|phục vụ)\s+(.{4,100})",
                sentence,
                re.I,
            )
            if not match:
                match = re.match(r"\s*(?:chỉ\s+)?(?:sử dụng|dùng|phục vụ)\s+(.{4,100})", sentence, re.I)
            if not match:
                match = re.search(
                    r"\bmua\s+(?:xe|ô tô|tài sản|hàng hóa|hàng hoá).{0,60}?\bđể\s+(.{4,100})", sentence, re.I
                )
            if match and not re.search(r"\b(?:gì|nào|không rõ|chưa rõ|hay|hoặc)\b", match[1], re.I):
                return True
    return False


def unit_accounting_choice(state: dict) -> str | None:
    """Validate the current user's slot answer, never an assistant assertion."""
    last = next((m for m in reversed(state.get("history", [])) if m.get("role") == "assistant"), {})
    choice = re.fullmatch(r"\s*(?:hạch toán\s+)?(phụ thuộc|độc lập)[.!]?\s*", state.get("question", ""), re.I)
    if clarification_for("unit_accounting") in last.get("content", "") and choice:
        return choice[1].lower()
    for sentence in re.split(r"[.!;\n]", state.get("question", "")):
        if "?" in sentence or UNCERTAIN.search(sentence) or re.search(r"\b(?:hay|hoặc)\b", sentence, re.I):
            continue
        match = UNIT_ACCOUNTING.search(sentence)
        if match and not re.search(r"\b(?:không|chưa)\b", sentence[max(0, match.start() - 20):match.start()], re.I):
            return match[1].lower()
    return None


def has_unit_accounting(state: dict) -> bool:
    if unit_accounting_choice(state):
        return True
    resolution = state.get("conversation_resolution")
    requests = (resolution or {}).get("requests", (state.get("conversation_memory") or {}).get("requests", []))
    if resolution:
        relevant = set(resolution.get("related_turn_ids", [])) if resolution["mode"] != "new_topic" else set()
        relevant.update(f["source_turn_id"] for f in resolution.get("active_facts", [])
                        if f.get("field") == "unit_accounting" and resolution["mode"] != "new_topic")
        if any(r["turn_id"] in relevant and (r.get("confirmed_fields") or {}).get("unit_accounting")
               in {"phụ thuộc", "độc lập"} for r in requests):
            return True
        texts = [state.get("question", ""), *(r["question"] for r in requests if r["turn_id"] in relevant),
                 *(m["content"] for m in state.get("history", [])
                   if m.get("role") == "user" and m.get("message_id") in relevant)]
    else:
        texts = user_texts(state)
    for text in texts:
        for sentence in re.split(r"[.!;\n]", text):
            if "?" in sentence or UNCERTAIN.search(sentence) or re.search(r"\b(?:hay|hoặc)\b", sentence, re.I):
                continue
            match = UNIT_ACCOUNTING.search(sentence)
            if match and not re.search(r"\b(?:không|chưa)\b", sentence[max(0, match.start() - 20):match.start()], re.I):
                return True
    return False


def confirmed_company_context(state: dict) -> dict:
    """Keep a user's explicit type choice across turns without losing a more specific saved profile."""
    context = dict(state.get("company_context") or {})
    known = business_type(state)
    saved = business_type({"company_context": context})
    if known is not None and known != saved:
        context["business_type"] = "Doanh nghiệp" if known == "corporate" else "Hộ, cá nhân kinh doanh"
    return context


def personally_applied(claim: str) -> bool:
    text = normalize(claim)
    if (
        re.match(r"^(?:nếu|trong trường hợp|trường hợp)\b", text)
        and not re.match(r"^(?:trong )?trường hợp (?:của )?(?:bạn|anh/chị)\b", text)
        and not re.search(r"\b(?:như vậy|do đó|vì vậy)\b", text)
    ):
        return False
    if re.match(r"^đối với (?:hộ kinh doanh|cá nhân kinh doanh)\b", text) and not PERSONAL.search(text):
        return False
    return bool(PERSONAL.search(text))


def use_exception(source: str) -> str | None:
    for marker in USE_EXCEPTION.finditer(source):
        # 'khấu trừ' and 'được trừ' describe a deduction, not a use-based exception.
        if marker[0].lower() == "trừ" and normalize(source[: marker.start()]).endswith(("khấu", "được")):
            continue
        clause = re.split(r"[.\n]", source[marker.start() : marker.start() + 600], maxsplit=1)[0]
        if re.search(r"\b(?:sử dụng|dùng|mục đích)\b", clause, re.I):
            return clause
    return None


def application_risks(state: dict, answer: dict) -> list[ApplicabilityRisk]:
    if (
        state.get("source_type") == "user_guide"
        or answer.get("needs_clarification")
        or answer.get("insufficient_context")
    ):
        return []
    contexts = {c["label"]: c for c in state.get("context_chunks", [])}
    if not answer.get("citations"):
        return []
    known_type, use_known = business_type(state), has_asset_use(state)
    accounting_known = has_unit_accounting(state)
    risks = []
    for number, claim in enumerate(split_claims(answer.get("answer", "")), 1):
        wrong_corporate_scope = bool(CORPORATE.search(claim)) and not HOUSEHOLD.search(claim)
        accounting = UNIT_CLASSIFICATION.search(claim) if not re.match(
            r"\s*(?:nếu|trường hợp|trong trường hợp)\b", claim, re.I) else None
        if not personally_applied(claim) and not wrong_corporate_scope and not accounting:
            continue
        for citation in item_citations(answer, "claims", number, claim):
            label = citation.get("label")
            if label not in contexts:
                continue
            quote = citation.get("quote", "")
            if accounting and not accounting_known and normalize(accounting[0]) not in normalize(quote):
                risks.append(ApplicabilityRisk(number, label, quote, "unit_accounting"))
            if (
                HOUSEHOLD.search(quote)
                and not CORPORATE.search(quote)
                and (known_type != "household" or wrong_corporate_scope)
            ):
                risks.append(
                    ApplicabilityRisk(
                        number, label, quote, "business_type", known_type == "corporate" or wrong_corporate_scope
                    )
                )
            source = contexts[label]["content"]
            exception = use_exception(source)
            if exception and ASSET.search(state.get("question", "")) and not use_known:
                risks.append(ApplicabilityRisk(number, label, exception, "purpose"))
    return list(dict.fromkeys(risks))
