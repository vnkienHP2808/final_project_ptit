"""Load the versioned supplemental-context inventory without changing corpus metadata."""

import json
from functools import lru_cache
from pathlib import Path

from app.shared.errors import IncompleteLegalContext


@lru_cache
def reviewed_policy_links() -> list[dict]:
    try:
        return json.loads(
            (Path(__file__).resolve().parents[2] / "data/legal_context_links.v1.json").read_text(encoding="utf-8")
        )["links"]
    except (OSError, KeyError, ValueError) as exc:
        raise IncompleteLegalContext("Reviewed supplemental context inventory is unavailable") from exc
