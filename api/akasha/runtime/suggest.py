"""'Did you mean ...?'"""

from __future__ import annotations
from difflib import get_close_matches
from typing import Iterable


def did_you_mean(name: str, options: Iterable[str]) -> str:
    found = get_close_matches(name, [o for o in options if not o.startswith("<")], n=1, cutoff=0.6)
    return f"Did you mean '{found[0]}'?" if found else ""
