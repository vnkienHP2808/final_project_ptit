"""Aliases for Python import paths retained during the architecture migration."""

import sys
from importlib import import_module


def redirect(name: str, target: str) -> None:
    sys.modules[name] = import_module(target)
