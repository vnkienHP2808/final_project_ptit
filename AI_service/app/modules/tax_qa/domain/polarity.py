"""Narrow, evidence-bound checks for a parenthetical exclusion widened into a list.

This is not a Vietnamese entailment parser. Only exact revenue-list terms in a
real cited sentence are checked. Other constructions remain the model checker's
responsibility; this module never selects a tax rate or resolves legal conflicts.
"""

import re
from dataclasses import dataclass

from app.modules.tax_qa.domain.citations import normalize, quote_in_source, split_claims, text_labels
from app.modules.tax_qa.domain.evidence import item_citations

PAREN_EXCLUSION = re.compile(r"\(không bao gồm\s+[^()]+\)\s*,\s*([^.;\n]+)", re.I)
NEGATION = re.compile(r"không bao gồm\s+([^.;\n]+)", re.I)
POSITIVE_BOUNDARY = re.compile(r"\)|\b(?:nhưng|còn|tuy nhiên|vẫn bao gồm|có bao gồm|bao gồm)\b", re.I)
REVENUE_TERM = re.compile(r"\b(?:doanh thu|thu nhập)\s+", re.I)


@dataclass(frozen=True)
class PolarityRisk:
    surface: str
    item_id: int
    label: str
    term: str
    quote: str


def included_revenue_terms(quote: str) -> list[str]:
    """Recover only explicit sibling terms after a closed exclusion parenthesis."""
    terms = []
    for match in PAREN_EXCLUSION.finditer(normalize(quote)):
        # Bound trailing provenance; it is not part of the enumerated noun.
        tail = re.split(r"\s+(?:trên|theo|của)\s+", match[1], maxsplit=1)[0]
        for item in re.split(r",\s*|\s+và\s+", tail):
            term = item.strip(" ,:")
            if REVENUE_TERM.match(term) and len(term.split()) >= 3:
                terms.append(term)
    return list(dict.fromkeys(terms))


def polarity_risks(answer: dict, contexts: list[dict]) -> list[PolarityRisk]:
    by_label = {c["label"]: c["content"] for c in contexts}
    risks = []
    surfaces = [("answer", split_claims(answer.get("answer", ""))), ("caveat", answer.get("caveats", []))]
    for surface, items in surfaces:
        for item_id, text in enumerate(items, 1):
            claim = normalize(text)
            # Only labels explicitly attached to this statement can justify it.
            for citation in item_citations(answer, "claims" if surface == "answer" else "caveats", item_id, text):
                label, quote = citation.get("label"), citation.get("quote", "")
                if label not in text_labels(text) or not quote_in_source(quote, by_label.get(label, "")):
                    continue
                for term in included_revenue_terms(quote):
                    for neg in NEGATION.finditer(claim):
                        scope = POSITIVE_BOUNDARY.split(neg[1], maxsplit=1)[0]
                        if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", scope):
                            risk = PolarityRisk(surface, item_id, label, term, quote)
                            if risk not in risks:
                                risks.append(risk)
    return risks


def revenue_focuses(answer: dict, contexts: list[dict]) -> dict[int, list[str]]:
    """Subchecks retain their parent claim ID, so failed parts cannot be lost."""
    by_label = {c["label"]: c["content"] for c in contexts}
    focuses = {}
    for item_id, text in enumerate(split_claims(answer.get("answer", "")), 1):
        terms = []
        for citation in item_citations(answer, "claims", item_id, text):
            label, quote = citation.get("label"), citation.get("quote", "")
            if label in text_labels(text) and quote_in_source(quote, by_label.get(label, "")):
                terms.extend(term for term in included_revenue_terms(quote) if term in normalize(text))
        if terms:
            focuses[item_id] = list(dict.fromkeys(terms))
    return focuses
