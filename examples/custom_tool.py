"""Example: registering a custom tool.

Use this as a template when you want to add project-local tools without
touching `agent/tools.py`. After `import examples.custom_tool`, both
`reverse` and `word_count` are available — just list them under
`tools.enabled` in YAML.

Two paths:

1) Quick — use the helper decorator. Works as soon as the module is
   imported, no extra wiring.

       from agent.tools import register_tool

       @register_tool("my_tool")
       def my_tool(x: str) -> str:
           '''Tool docstring becomes the LLM-facing description.'''
           return x.upper()

   Import the module before constructing the Agent (e.g. at the top of
   `app.py` or in a custom entrypoint).

2) Explicit — use raw `@tool` and pass a populated registry to the Agent.
   Useful when you can't decorate (importing from another package) or
   want runtime control over which tools are active.

       from langchain_core.tools import tool
       from agent.tools import default_registry
       from agent import Agent, load_config

       @tool
       def external_tool(q: str) -> str:
           '''Look something up.'''
           return ...

       registry = default_registry()
       registry.register("external_tool", external_tool)
       agent = Agent(load_config("config.yaml"), registry=registry)

   Note: `default_registry()` returns a fresh instance each call, so
   `registry.register(...)` only affects the local instance. The
   `Agent(config, registry=registry)` line is what makes it stick.
"""
from __future__ import annotations

from langchain_core.tools import tool

from agent.tools import register_tool


@register_tool("reverse")
def reverse(text: str) -> str:
    """Reverse the input text character by character.

    Args:
        text: The string to reverse.
    """
    return text[::-1]


@register_tool("word_count")
def word_count(text: str) -> str:
    """Count words, characters, and lines in a piece of text.

    Args:
        text: Input text to analyze.
    """
    words = len(text.split())
    chars = len(text)
    lines = text.count("\n") + (1 if text else 0)
    return f"words={words} chars={chars} lines={lines}"
