"""Exclude reviewed extraction defects; never invent replacement legal wording.

The hash below is the flattened Article 7 equation whose grouping brackets are
visible in 113/VBHN-VPQH PDF page 8 and 67/2025/QH15 PDF page 7. See the review
artifact CONVERSATION_MEMORY_COMPLETION_20261027.md. Other rows remain untouched.
"""

import hashlib
import re

from app.modules.tax_qa.domain.citations import split_claims

QUARANTINED_ROW_HASHES = frozenset({"ea1dd780552a69c40eb42570fe0140e41083d948fb6a49252f3e7ee99e850b4b"})


def exclude_reviewed_rows(content: str) -> tuple[str, list[str]]:
    retained, rejected = [], []
    for line in content.splitlines():
        digest = hashlib.sha256(" ".join(line.split()).casefold().encode()).hexdigest()
        if digest in QUARANTINED_ROW_HASHES:
            rejected.append(digest)
        else:
            retained.append(line)
    return "\n".join(retained), rejected


def formula_subject_failures(answer: dict) -> list[int]:
    """A table equation cannot silently become a definition of a different quantity."""
    failures = []
    citations = answer.get("citations", [])
    bindings = answer.get("evidence_bindings", {}).get("claims", [])
    for number, claim in enumerate(split_claims(answer.get("answer", "")), 1):
        if not re.search(r"=|được (?:xác định|tính) bằng", claim, re.I) or number > len(bindings):
            continue
        subjects = []
        for index in bindings[number - 1]:
            if 1 <= index <= len(citations):
                quote = citations[index - 1].get("quote", "")
                match = re.match(r"^([^|=]+)\s*\|\s*=\s*\|", quote)
                if match:
                    # Quote blocks preserve the preceding "...như sau:" heading.
                    # Only the final cell before '| = |' is the equation's LHS;
                    # treating the heading as part of it rejects correct formulas.
                    cell = re.split(r"[:\n]", match[1])[-1].strip()
                    cell = re.sub(r"^\d+[.)]\s*", "", cell)
                    subjects.append(" ".join(cell.casefold().split()))
        if subjects and not any(subject in " ".join(claim.casefold().split()) for subject in subjects):
            failures.append(number)
    return failures
