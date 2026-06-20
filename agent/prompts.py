"""System prompt rendering with Jinja2.

Uses StrictUndefined so a missing variable fails at load time rather than
silently producing an empty string in the final prompt.
"""
from __future__ import annotations

from jinja2 import Environment, StrictUndefined

_ENV = Environment(
    undefined=StrictUndefined,
    autoescape=False,
    keep_trailing_newline=True,
)


def render_prompt(template: str, variables: dict[str, object]) -> str:
    """Render `template` with `variables`. Raises on missing keys."""
    return _ENV.from_string(template).render(**variables)
