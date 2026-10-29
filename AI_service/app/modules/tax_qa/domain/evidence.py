"""Resolve the exact citations assigned to an item without collapsing source labels."""

from app.modules.tax_qa.domain.citations import split_claims, text_labels


class EvidenceBindingError(ValueError):
    """A bound answer must not silently fall back to another item's evidence."""


def validate_evidence_bindings(answer: dict) -> None:
    if "evidence_bindings" not in answer:
        return  # Historical answers carry labels only.
    bindings, citations = answer["evidence_bindings"], answer.get("citations", [])
    if not isinstance(bindings, dict):
        raise EvidenceBindingError("evidence_bindings must contain claims and caveats")
    for surface, texts in (("claims", split_claims(answer.get("answer", ""))),
                           ("caveats", answer.get("caveats", []))):
        groups = bindings.get(surface)
        if not isinstance(groups, list) or len(groups) != len(texts):
            raise EvidenceBindingError(f"{surface}: expected one evidence binding per item")
        for item_id, (text, indices) in enumerate(zip(texts, groups, strict=True), 1):
            if (not isinstance(indices, list) or not indices
                    or any(type(i) is not int or not 1 <= i <= len(citations) for i in indices)
                    or len(indices) != len(set(indices))):
                raise EvidenceBindingError(f"{surface} {item_id}: invalid citation indices")
            labels = {citations[i - 1].get("label") for i in indices}
            if labels != text_labels(text):
                raise EvidenceBindingError(f"{surface} {item_id}: labels differ from assigned citations")


def item_citations(answer: dict, surface: str, item_id: int, text: str) -> list[dict]:
    """Use 1-based indices for bound answers; keep *all* matching quotes for legacy."""
    citations = answer.get("citations", [])
    if "evidence_bindings" in answer:
        validate_evidence_bindings(answer)
        return [citations[i - 1] for i in answer["evidence_bindings"][surface][item_id - 1]]
    labels = text_labels(text)
    return [c for c in citations if not labels or c.get("label") in labels]


def evidence_cards(answer: dict) -> list[dict]:
    """One explicit evidence card per claim/caveat, including stable citation indices."""
    validate_evidence_bindings(answer)
    cards, citations = [], answer.get("citations", [])
    for surface, texts in (("claims", split_claims(answer.get("answer", ""))),
                           ("caveats", answer.get("caveats", []))):
        for item_id, text in enumerate(texts, 1):
            if "evidence_bindings" in answer:
                refs = answer["evidence_bindings"][surface][item_id - 1]
            else:
                refs = [i for i, c in enumerate(citations, 1) if c.get("label") in text_labels(text)]
            cards.append({"surface": surface, "item_id": item_id, "text": text,
                          "selected_quotes": [{"citation_index": i, **citations[i - 1]} for i in refs]})
    return cards
