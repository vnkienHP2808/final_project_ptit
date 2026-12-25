"""One outcome per request unit (spec 2026-10-30 §3): a unit without a source or still missing a fact no longer
discards the units that are answered. Pure functions over a rendered v19 answer and its case checks."""

from app.modules.tax_qa.domain.citations import normalize, split_claims
from app.modules.tax_qa.workflows.case_resolution import VALUE_FIELDS
from app.shared.money import scan_amounts

OUTCOME = {"resolved": "answered", "not_required": "answered", "source_missing": "no_source",
           "missing_facts": "asks"}


def unit_outcomes(checks: list[dict], claim_units: list[str] | None = None) -> dict[str, str]:
    """A unit marked source_missing that still has claims is "partial": its sourced claims are kept and checked one
    by one, and a code-made caveat says the rest has no source. Live 30/10 both the cheap and a 10x answer model
    marked a whole unit source_missing over one unsourced side point and wrote sourced claims beside it; the old
    rule (source_missing ⇒ refuse) threw those claims away in 6 runs."""
    with_claims = set(claim_units or [])
    return {c["unit_id"]: "partial" if c["status"] == "source_missing" and c["unit_id"] in with_claims
            else OUTCOME[c["status"]] for c in checks}


def known_amounts(text: str) -> set:
    """Amount values already given (user/company facts, cited rule sentences); unreadable text gives none."""
    return {a.value for a in scan_amounts(text) or []}


SURFACES = {"claims": "claim_units", "caveats": "caveat_units"}
# A claim that opens with one of these states a branch as the source's own condition ("Nếu ... thì ..."), the general
# rule spec §3.1 lets an asks part keep; it does not place the user's case in that branch. Live 30/10 the drop of every
# claim citing the branch sentence removed such rules too and left only a question (002, 022, 027, 043).
CONDITIONAL_OPENERS = ("nếu ", "trường hợp ", "khi ", "đối với trường hợp ", "với trường hợp ")


def states_branch_conditionally(claim: str, application: dict | None) -> bool:
    return application is None and " ".join(claim.lower().split()).startswith(CONDITIONAL_OPENERS)


def violating_claims(answer: dict, checks: list[dict], *, known_text: str = "",
                     surface: str = "claims") -> dict[int, str]:
    """Claims code removes without asking a model: a claim of a unit without a source, a claim that cites the very
    sentence of a branch whose deciding fact is unknown (it would pick that branch) unless it states that branch as a
    condition without applying it to the case, and a money amount while a
    value it depends on is unknown (layers 1–2). An amount restating a figure of known_text (the user's facts) or
    of the claim's own cited quote is not computed, so "doanh thu 2,5 tỷ không quá 3 tỷ nên 15%" is kept.
    surface="caveats" applies the same checks to the rendered caveats, which reach the user as well."""
    bindings = answer.get("evidence_bindings") or {}
    units = bindings.get(SURFACES[surface])
    if units is None:
        return {}
    by_unit = {c["unit_id"]: c for c in checks}
    claims = split_claims(answer.get("answer", "")) if surface == "claims" else list(answer.get("caveats", []))
    if len(claims) != len(units) or len(bindings.get(surface, [])) != len(units):
        # Fail closed: a misaligned zip could keep a claim that picks an unknown branch.
        return {n: "claim_alignment_unknown" for n in range(1, len(units) + 1)}
    citations = answer.get("citations", [])
    claim_units = set(bindings.get("claim_units") or [])
    applications = bindings.get("claim_applications") if surface == "claims" else None
    items = bindings.get("claim_items") if surface == "claims" else None
    # A statement is split into claims at ";", so the condition it opened with is read from its first claim (live
    # 30/10 008: "Nếu ... thì được khấu trừ; phải có hồ sơ chứng minh" lost its second clause).
    opening = {}
    if items and len(items) == len(claims):
        for claim, item in zip(claims, items, strict=True):
            opening.setdefault(item, claim)
    given = known_amounts(known_text)
    reasons: dict[int, str] = {}
    for n, (claim, unit, refs) in enumerate(zip(claims, units,
                                                bindings.get(surface, []), strict=False), 1):
        check = by_unit.get(unit)
        if check is None:
            continue
        if check["status"] == "source_missing":
            # A partial unit keeps its claims for the checker; a caveat of a unit with no claim at all has no source.
            if surface == "caveats" and unit not in claim_units:
                reasons[n] = "unit_source_missing"
            continue
        unknown = [c for c in check.get("conditions", []) if c.get("state") == "unknown"]
        if not unknown:
            continue
        branch_quotes = {(c["label"], normalize(c["quote"])) for c in unknown}
        cited = {(citations[i - 1]["label"], normalize(citations[i - 1].get("quote", "")))
                 for i in refs if 1 <= i <= len(citations)}
        application = applications[n - 1] if applications and n <= len(applications) else None
        lead = opening.get(items[n - 1], claim) if opening else claim
        if cited & branch_quotes and not states_branch_conditionally(lead, application):
            reasons[n] = "selects_unknown_branch"
        elif {c["field"] for c in unknown} & VALUE_FIELDS:
            amounts = scan_amounts(claim)
            quoted = given | {v for i in refs if 1 <= i <= len(citations)
                              for v in known_amounts(citations[i - 1].get("quote", ""))}
            if amounts is None or any(a.value not in quoted for a in amounts):
                reasons[n] = "amount_with_unknown_value"
    return reasons


def no_source_caveats(answer: dict, checks: list[dict], request_units: list[dict]) -> list[str]:
    quotes = {u["unit_id"]: " ".join(u.get("request_quote", "").split()) for u in request_units}
    units = (answer.get("evidence_bindings") or {}).get("claim_units")
    remaining = set(units or [])
    caveats = []
    for unit, outcome in unit_outcomes(checks, units).items():
        if outcome == "partial":
            caveats.append(f"Nguồn trong kho chưa đủ để trả lời đầy đủ phần \"{quotes.get(unit, '')}\".")
        elif outcome == "no_source" or (outcome == "answered" and units is not None and unit not in remaining):
            caveats.append(f"Chưa đủ căn cứ trong kho để trả lời phần \"{quotes.get(unit, '')}\".")
    return caveats


def plan_violations(answer: dict, checks: list[dict], plan: dict | None) -> list[dict]:
    """Spec case-planning §5.3: a planned case with a fixed rule that no claim or caveat of its unit cites, and a
    statement citing the rules of two planned cases with different rules (live 30/10 022: "sai mã số thuế hoặc tên
    hàng" put under one procedure). A case whose rule is the asked unknown condition is the question's own option."""
    bindings = answer.get("evidence_bindings") or {}
    claim_units = bindings.get("claim_units")
    if not plan or claim_units is None:
        return []
    citations = answer.get("citations", [])

    def cited(refs):
        return {(citations[i - 1]["label"], normalize(citations[i - 1].get("quote", "")))
                for i in refs if 1 <= i <= len(citations)}

    said: dict[str, set] = {}
    for unit, refs in [*zip(claim_units, bindings.get("claims", []), strict=False),
                       *zip(bindings.get("caveat_units") or [], bindings.get("caveats", []), strict=False)]:
        said.setdefault(unit, set()).update(cited(refs))
    items = bindings.get("claim_items")
    if items is None:
        items = list(range(1, len(claim_units) + 1))
    elif len(items) != len(claim_units):
        return []  # unreadable bindings: fail closed like violating_claims, never crash the node
    statements: dict[int, dict] = {}
    for n, (unit, refs) in enumerate(zip(claim_units, bindings.get("claims", []), strict=False), 1):
        entry = statements.setdefault(items[n - 1], {"unit": unit, "keys": set(), "claims": []})
        entry["keys"].update(cited(refs))
        entry["claims"].append(n)
    by_unit = {c["unit_id"]: c for c in checks}
    violations = []
    for unit in plan["units"]:
        check = by_unit.get(unit["unit_id"])
        if check is None or check["status"] == "source_missing":
            continue
        unknown = {(c["label"], normalize(c["quote"])) for c in check.get("conditions", [])
                   if c.get("state") == "unknown" and c.get("quote")}
        fixed = [(b, (b["source"]["label"], normalize(b["source"]["quote"]))) for b in unit["branches"]
                 if b["source"]]
        for b, key in fixed:
            if key not in said.get(unit["unit_id"], set()) and key not in unknown:
                violations.append({"kind": "missing_branch", "unit_id": unit["unit_id"], "branch_id": b["id"],
                                   "label": b["source"]["label"], "quote_index": b["source"]["quote_index"],
                                   "quote": b["source"]["quote"]})
        for item, entry in statements.items():
            hits = [(b, key) for b, key in fixed if entry["unit"] == unit["unit_id"] and key in entry["keys"]]
            if len({key for _, key in hits}) >= 2:
                violations.append({"kind": "merged_branches", "unit_id": unit["unit_id"], "statement": item,
                                   "branch_ids": [b["id"] for b, _ in hits], "claims": entry["claims"]})
    return violations
