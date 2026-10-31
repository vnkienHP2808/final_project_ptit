"""Lossless search-metadata normalization; facts, scope and evidence are never repaired here."""

from copy import deepcopy
from typing import ClassVar

from pydantic import PrivateAttr, model_validator


def normalize_keywords(value, budget, *, max_query_length):
    if not isinstance(value, dict) or not isinstance(value.get("query"), str):
        return value, None
    words = value.get("keywords")
    if not isinstance(words, list) or len(words) > 20 or any(not isinstance(w, str) for w in words):
        return value, None
    distinct, seen = [], set()
    for word in words:
        key = " ".join(word.split()).casefold()
        if key and key not in seen:
            distinct.append(word)
            seen.add(key)
    overflow = distinct[budget:]
    query = value["query"]
    append = [word for word in overflow if " ".join(word.split()).casefold() not in " ".join(query.split()).casefold()]
    if append:
        query += "; " + "; ".join(append)
        if len(query) > max_query_length:
            return value, None  # Keep the original validator/repair path; never truncate the query.
    if distinct[:budget] == words and query == value["query"]:
        return value, None
    return {**value, "keywords": distinct[:budget], "query": query}, {
        "original_count": len(words), "kept_count": len(distinct[:budget]),
        "overflow_count": len(overflow), "appended_to_query": len(append), "all_terms_preserved": True}


def optimized_rewrite_base(base):
    class NormalizedRewrite(base):
        provider_compact_schema: ClassVar[bool] = True
        _keyword_adjustments: list[dict] = PrivateAttr(default_factory=list)

        @model_validator(mode="wrap")
        @classmethod
        def safe_search_metadata(cls, value, handler):
            prepared = deepcopy(value)
            prepared, adjustment = normalize_keywords(prepared, 5, max_query_length=2000)
            changes = [{"scope": "global", **adjustment}] if adjustment else []
            if isinstance(prepared, dict) and isinstance(prepared.get("units"), list):
                for i, unit in enumerate(prepared["units"]):
                    prepared["units"][i], adjustment = normalize_keywords(unit, 4, max_query_length=600)
                    if adjustment:
                        changes.append({"scope": f"unit_{i + 1}", **adjustment})
            result = handler(prepared)  # All original provenance/semantic validators still run.
            result._keyword_adjustments = changes
            return result
    return NormalizedRewrite
