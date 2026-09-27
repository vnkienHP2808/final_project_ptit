"""Versioned prompt files: app/prompts/<name>.<version>.md with `### SYSTEM` and `### USER` sections.

Placeholders use {{variable}}; rendering fails loudly when a variable is missing.
"""

import re
from functools import lru_cache
from pathlib import Path

PROMPT_DIR = Path(__file__).parent
PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*\}\}")
SECTION = re.compile(r"^###\s+(SYSTEM|USER)\s*$", re.MULTILINE)


@lru_cache
def load_prompt(name: str, version: str) -> tuple[str, str]:
    text = (PROMPT_DIR / f"{name}.{version}.md").read_text(encoding="utf-8")
    parts = SECTION.split(text)
    sections = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    if "SYSTEM" not in sections or "USER" not in sections:
        raise ValueError(f"prompt {name}.{version} must have ### SYSTEM and ### USER sections")
    return sections["SYSTEM"], sections["USER"]


def _fill(template: str, variables: dict[str, object]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in variables:
            raise KeyError(f"missing prompt variable: {key}")
        return str(variables[key])

    return PLACEHOLDER.sub(replace, template)


def render_prompt(name: str, version: str = "v1", **variables: object) -> tuple[str, str]:
    system, user = load_prompt(name, version)
    return _fill(system, variables), _fill(user, variables).strip()
