"""What the law tools do (spec 2026-11-18-agent-tools), shared by the chat agent (nodes/agent.py) and the MCP server
(entrypoints/mcp_server.py). Both run the chat's own retrieve node and retrieval port; neither calls a model here."""

import re
from dataclasses import replace
from datetime import date

from app.modules.tax_qa.domain.product_resolution import normalized
from app.modules.tax_qa.workflows.agent_tools import article_path, document_number
from app.shared.errors import IncompleteLegalContext, RetrievalError

# The clause part of a structure path: "Điều 9 > Khoản 3–6 > Điểm a" covers clauses 3 to 6 (ranges are one chunk).
CLAUSES = re.compile(r">\s*Khoản\s+(\d+)(?:\s*[–-]\s*(\d+))?")
TITLE_NOTE = re.compile(r"\s*\([^)]*\)\s*$")  # "Luật Thuế thu nhập doanh nghiệp (văn bản hợp nhất)"
CONSOLIDATED = re.compile(r"^\s*văn bản hợp nhất\s+", re.I)  # "Văn bản hợp nhất Luật Thuế giá trị gia tăng"


def title_key(title: str) -> str:
    """A document title compared by name: the consolidated marking (leading "Văn bản hợp nhất", a note in brackets),
    case, accents and punctuation aside. scripts/build_consolidated_copies.py pairs originals with copies by it."""
    return normalized(CONSOLIDATED.sub("", TITLE_NOTE.sub("", title)))


def search_lanes(question: str, searches: list, alone: frozenset[int] = frozenset()) -> list[dict]:
    """Each search as one lane of the chat's retrieve node; a lane in `alone` (0-based) is searched without the
    question (a search in the law's words: the question's words drowned it, 09/12)"""
    return [{"unit_id": f"S{i}", "request_quote": question,
             "query": s.query if i - 1 in alone else s.query + "\n" + question,
             "fallback_query": s.query, "keywords": [], "tax_type": s.tax_type, "requested_kinds": []}
            for i, s in enumerate(searches, 1)]


def place(seed) -> dict:
    """Where a passage left out for lack of room stands, so the agent can read_article it."""
    return {"where": f"{seed.structure_path} {seed.document_number}", "lanes": list(seed.unit_ids)}


async def search_seeds(retrieve, retrieval, state: dict, question: str, known_ids: set[str], searches: list,
                       room: int, max_new: int) -> tuple[list, int, list[dict]]:
    """search_law: each search is one lane of the chat's retrieve node (relevance gate, JEV or local ranking); each
    new seed is expanded alone inside the room left (parent article, amendments), so the passages come with their
    legal closure. `max_new` counts the seeds, not what comes with them: counted together, the heading of an annex took
    the place of the second passage found, the one that answered (17/12, 9.141). `room` bounds the rest. Returns the
    new passages, the room left and a log entry per seed (with the lanes that found it)."""
    found = await retrieve({**state, "request_units": search_lanes(question, searches)})
    if found.get("response"):  # the retrieve node turned a store failure into its safe answer
        raise RetrievalError("search failed")
    known, added, log, taken = set(known_ids), [], [], 0
    for seed in found.get("candidates", []):
        if taken >= max_new or seed.chunk_id in known:
            continue
        try:
            passages = await expand_within(retrieval, [replace(seed, unit_ids=[])], room, state.get("on_date"), known)
        except IncompleteLegalContext:
            log.append({"seed": seed.chunk_id, "skipped": "budget", **place(seed)})
            continue
        passages = [p for p in passages if p.chunk_id not in known]
        cost = sum(p.token_count for p in passages)
        if not passages or cost > room:
            log.append({"seed": seed.chunk_id, "skipped": "budget", **place(seed)} if passages
                       else {"seed": seed.chunk_id, "skipped": "known"})
            continue
        room -= cost
        known.update(p.chunk_id for p in passages)
        added += passages
        taken += 1
        log.append({"seed": seed.chunk_id, "units": list(seed.unit_ids), "added": [p.chunk_id for p in passages]})
    return added, room, log


async def expand_within(retrieval, seeds: list, room: int, on_date: date | None, held: set[str]) -> list:
    """expand_context, where an amendment the context already holds takes no room a second time: live 17/12 a
    231-token penalty article was refused because its amending decrees, there since the search before, were counted
    again. The caller still drops the held passages and checks what is new against `room`."""
    try:
        return await retrieval.expand_context(seeds, room, on_date=on_date)
    except IncompleteLegalContext:
        lookup = getattr(retrieval, "companion_tokens", None)
        again = await lookup(seeds, on_date, held) if held and lookup else 0
        if not again:
            raise
        return await retrieval.expand_context(seeds, room + again, on_date=on_date)


def covers(path: str, clause: int) -> bool:
    match = CLAUSES.search(path)
    return bool(match) and int(match.group(1)) <= clause <= int(match.group(2) or match.group(1))


def named_document(reference: str, documents: list[tuple]) -> str | None:
    """The number of the document in force whose title is the name the reference gives ("Luật Thuế thu nhập doanh
    nghiệp"), a note in brackets aside; the latest in force when several match. None when no title matches."""
    name = title_key(reference)
    matches = [(number, start) for number, title, start in documents if title_key(title) == name]
    return max(matches, key=lambda m: m[1] or date.min)[0] if matches else None


def consolidated_copy(number: str, copies: dict, documents: list[tuple]) -> str | None:
    """The consolidated copy in force of an original the corpus deliberately does not hold (catalog: not_preferred,
    e.g. 320/2025/NĐ-CP read through 19/VBHN-BTC); the latest in force when several are listed."""
    entry = copies.get(number) or {}
    listed, name = set(entry.get("copies", [])), title_key(entry.get("title", ""))
    # a copy's number alone may name two documents (01/VBHN-VPQH consolidated both the VAT and the CIT law)
    in_force = [(n, start) for n, title, start in documents if n in listed and title_key(title) == name]
    return max(in_force, key=lambda m: m[1] or date.min)[0] if in_force else None


def missing_in_corpus(why: str) -> bool:
    """read_article added nothing because the corpus lacks the document or the article, not because the context
    already held it or it was too long (spec 2026-11-20-web-search §3: search_web opens after that)."""
    return why.startswith(("Kho không có ", "Không xác định được văn bản"))


async def article_passages(retrieval, reference: str, article: int, clause: int | None, on_date: date | None,
                           room: int, known_ids: set[str] = frozenset(), known_paths: set[tuple] = frozenset()
                           ) -> tuple[list, str]:
    """read_article: `Điều {article}` (or its clause `clause`) of the document named by number or by title, in force on
    `on_date`, expanded like a search seed (a clause takes its whole article when it fits, amendments come along),
    minus what the caller holds, within `room` tokens. Returns (passages, why nothing was added, or a note on what was
    read instead when the clause has no passage of its own)."""
    path = article_path(article)
    number = document_number(reference)
    if number is None and (lookup := getattr(retrieval, "documents_in_force", None)):
        number = named_document(reference, await lookup(on_date))
    if article < 1 or (clause is not None and clause < 1):
        return [], "Số Điều hoặc số khoản không hợp lệ."
    if number is None:
        return [], (f"Không xác định được văn bản \"{reference}\" trong kho: ghi số hiệu (vd 181/2025/NĐ-CP) hoặc tên "
                    "đầy đủ của văn bản.")
    where = f"{path}{f' khoản {clause}' if clause else ''} {number}"
    if (number, path) in known_paths:
        return [], f"{path} {number} đã có trong NGUỒN."
    lookup = getattr(retrieval, "article_parts", None)
    parts = await lookup(number, path, on_date) if lookup else []
    note = ""
    copies = getattr(retrieval, "consolidated_copies", None)
    if not parts and lookup and copies and (documents := getattr(retrieval, "documents_in_force", None)):
        # an original the corpus keeps only as its consolidated copy: same article number in the copy
        if copy := consolidated_copy(number, copies(), await documents(on_date)):
            parts = await lookup(copy, path, on_date)
            note = f"Kho giữ {number} dưới dạng văn bản hợp nhất {copy}; đã đọc {path} của bản hợp nhất."
            where = f"{path}{f' khoản {clause}' if clause else ''} {copy}"
    whole = [p for p in parts if p.structure_path == path]
    seeds = [p for p in parts if covers(p.structure_path, clause)] if clause else whole
    if clause and not seeds and whole:
        # the store holds the article but no passage for that clause: the whole article, said so
        seeds = whole
        note = " ".join(filter(None, [note, f"Kho không có khoản {clause} riêng của {path}; đã đọc cả Điều."]))
    if not seeds:
        return [], f"Kho không có {where} còn hiệu lực ngày {on_date}."
    too_long = (f"{where} dài hơn chỗ còn lại; đọc theo khoản (clause) hoặc dùng search_law với nội dung cụ thể cần "
                "tìm.")
    try:
        passages = await expand_within(retrieval, [replace(p, context_role="retrieved", unit_ids=[]) for p in seeds],
                                       room, on_date, known_ids)
    except IncompleteLegalContext:
        return [], too_long
    passages = [p for p in passages if p.chunk_id not in known_ids]
    if not passages:
        return [], f"{where} đã có trong NGUỒN."
    if sum(p.token_count for p in passages) > room:
        return [], too_long
    return passages, note


async def case_passages(retrieval, chunk_ids: list[str], on_date: date | None, room: int,
                        known_ids: set[str] = frozenset()) -> tuple[list, str]:
    """The passages an expert cited for a case (CASE_STORE_20261127), in force on `on_date`, expanded like a search
    seed (parent article, amendments), minus what the caller holds, within `room` tokens. Returns (passages, why
    nothing was added: "" when something was, "known", "not_in_force" or "budget")."""
    wanted = [i for i in dict.fromkeys(chunk_ids) if i not in known_ids]
    lookup = getattr(retrieval, "passages_by_id", None)
    if not wanted or lookup is None:
        return [], "known"
    seeds = await lookup(wanted, on_date)
    if not seeds:
        return [], "not_in_force"
    try:
        passages = await expand_within(retrieval, [replace(p, context_role="retrieved", unit_ids=[]) for p in seeds],
                                       room, on_date, known_ids)
    except IncompleteLegalContext:
        return [], "budget"
    passages = [p for p in passages if p.chunk_id not in known_ids]
    if sum(p.token_count for p in passages) > room:
        return [], "budget"
    return passages, "" if passages else "known"


# A reference bound to a document number in the same sentence: "(khoản 6) Điều 47 Nghị định số 253/2026/NĐ-CP".
REFERENCE = re.compile(r"(?:khoản\s+(\d+)\s+)?Điều\s+(\d+)\b[^.;:]{0,80}?\b(\d+/(?:\d{4}/)?[A-ZĐ][\wĐđ]*(?:-[\wĐđ]+)*)",
                       re.I)


def unread_references(passages: list[dict], held: list[dict], limit: int = 5) -> list[str]:
    """The article references bound to a document number in the new passages' sentences whose article the context
    does not hold yet: what the tool result points out, so the model may read_article them (spec 2026-11-18)."""
    have = {(c.get("document_number"), (c.get("structure_path") or "").split(">")[0].strip()) for c in held}
    found: dict[tuple, str] = {}
    for passage in passages:
        for sentence in passage.get("quotes") or [passage.get("content", "")]:
            for clause, article, number in REFERENCE.findall(sentence):
                key = (document_number(number), article_path(int(article)))
                if key[0] and key not in have and key not in found:
                    found[key] = f"{'khoản ' + clause + ' ' if clause else ''}{key[1]} {key[0]}"
    return list(found.values())[:limit]
