"""Pure matching of reviewed supplemental reading links; does not decide tax treatment."""

from datetime import date

from app.modules.tax_qa.domain.retrieval import RetrievedChunk


def path_matches(actual: str, prefix: str) -> bool:
    return actual == prefix or actual.startswith(prefix + " >") or actual.startswith(prefix + " (phần ")


def matching_policy_links(chunks: list[RetrievedChunk], on_date: date, links: list[dict]) -> list[dict]:
    return [
        link
        for link in links
        if date.fromisoformat(link["effective_from"]) <= on_date < date.fromisoformat(link["effective_to"])
        and any(
            c.document_number == seed["document"]
            and path_matches(c.structure_path, seed["path"])
            and all(term.casefold() in " ".join(c.content.casefold().split()) for term in seed.get("contains_all", []))
            for c in chunks
            for seed in link["seeds"]
        )
    ]


def required_policy_targets(chunks: list[RetrievedChunk], on_date: date, links: list[dict]) -> set[tuple[str, str]]:
    targets = set()
    for link in matching_policy_links(chunks, on_date, links):
        targets.update((target["document"], target["path"]) for target in link["required"])
    return targets
