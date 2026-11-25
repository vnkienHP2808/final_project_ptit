"""SELECT-only form lookup over existing appendix chunks, independent of vectors."""

from datetime import date

from sqlalchemy import func, or_, select

from app.infrastructure.persistence.models import LegalChunk, LegalDocument
from app.modules.tax_qa.domain.forms import FormLookup, rank_forms


async def search_forms(session_factory, lookup: FormLookup, on_date: date, top_k: int):
    # Local import avoids a cycle: chunk_repository owns shared validity and
    # passage conversion; this adapter owns only the optional form query.
    from app.infrastructure.persistence.chunk_repository import as_passage, validity_filters

    if not lookup.terms:
        return []
    searchable = func.lower(func.regexp_replace(LegalChunk.content, r"\s+", " ", "g"))
    searchable = func.regexp_replace(searchable, r"\s*([-/])\s*", r"\1", "g")
    filters = [
        *validity_filters(on_date),
        LegalDocument.source_type == "legal",
        LegalChunk.level == "bieu_mau",
        or_(*(searchable.contains(term, autoescape=True) for term in lookup.terms)),
    ]
    if lookup.documents:
        filters.append(LegalDocument.document_number.in_(lookup.documents))
    async with session_factory() as session:
        rows = (
            await session.execute(
                select(LegalChunk, LegalDocument)
                .join(LegalDocument)
                .where(*filters)
                .order_by(LegalChunk.token_count, LegalChunk.id)
                .limit(100)
            )
        ).all()
    return rank_forms([as_passage(c, d, context_role="form") for c, d in rows], lookup, top_k)
