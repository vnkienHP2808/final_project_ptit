"""Fair bounded allocation, with no legal or semantic verdict inferred from a hit."""

from dataclasses import replace


def fair_context(lanes: list[list], limit: int) -> list:
    selected, by_id = [], {}
    for offset in range(max((len(lane) for lane in lanes), default=0)):
        for lane in lanes:
            if offset >= len(lane):
                continue
            chunk = lane[offset]
            if chunk.chunk_id in by_id:
                old = by_id[chunk.chunk_id]
                old.unit_ids = list(dict.fromkeys([*old.unit_ids, *chunk.unit_ids]))
            elif len(selected) < limit:
                copy = replace(chunk, unit_ids=list(chunk.unit_ids))
                selected.append(copy)
                by_id[copy.chunk_id] = copy
    return selected


def context_units(chunk, seeds) -> list[str]:
    return list(dict.fromkeys(unit for seed in seeds
                             if chunk.chunk_id in {seed.chunk_id, seed.parent_chunk_id}
                             for unit in seed.unit_ids))
