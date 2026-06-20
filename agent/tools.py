"""Tool registry and built-in tools.

Built-in tools are exposed by name through the default registry; the agent
config picks which ones to bind. Custom tools can be added two ways:

    1. Decorator (preferred for one-off / project-local tools):

           from agent.tools import register_tool

           @register_tool("my_tool")
           def my_tool(x: int) -> str:
               '''Tool docstring becomes the LLM-facing description.'''
               return str(x * 2)

    2. Manual registration (useful when importing from elsewhere):

           from agent.tools import ToolRegistry, default_registry
           from langchain_core.tools import tool

           @tool
           def external_tool(...): ...

           registry = default_registry()
           registry.register("external_tool", external_tool)
           agent = Agent(config, registry=registry)
"""
from __future__ import annotations

import ast
import operator
from datetime import datetime, timezone
from typing import Any, Callable

from langchain_core.tools import BaseTool, tool
from zoneinfo import ZoneInfo


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

class ToolRegistry:
    """A name -> BaseTool lookup with a couple of safety checks."""

    def __init__(self, tools: dict[str, BaseTool] | None = None) -> None:
        self._tools: dict[str, BaseTool] = dict(tools or {})

    def register(self, name: str, t: BaseTool) -> None:
        if name in self._tools:
            raise ValueError(f"Tool '{name}' already registered")
        self._tools[name] = t

    def get(self, name: str) -> BaseTool:
        try:
            return self._tools[name]
        except KeyError as exc:
            available = sorted(self._tools)
            raise KeyError(
                f"Tool '{name}' is not registered. Available: {available}"
            ) from exc

    def get_many(self, names: list[str]) -> list[BaseTool]:
        return [self.get(n) for n in names]

    def available(self) -> list[str]:
        return sorted(self._tools)


# ---------------------------------------------------------------------------
# Built-in tools
# ---------------------------------------------------------------------------

_BUILTIN: dict[str, BaseTool] = {}


def register_tool(name: str) -> Callable[[Callable[..., Any]], BaseTool]:
    """Decorator: register a function as a named tool in the default registry."""

    def deco(fn: Callable[..., Any]) -> BaseTool:
        t = tool(fn)
        if name in _BUILTIN:
            raise ValueError(f"Built-in tool '{name}' already registered")
        _BUILTIN[name] = t
        return t

    return deco


@register_tool("current_time")
def get_current_time(timezone: str = "UTC") -> str:
    """Return the current date and time in a given IANA timezone.

    Args:
        timezone: IANA timezone name, e.g. 'UTC', 'America/Sao_Paulo'.
    """
    try:
        tz = ZoneInfo(timezone)
    except Exception:
        tz = timezone.utc
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S %Z")


# ----- calculator ---------------------------------------------------------
# Tiny safe arithmetic evaluator. No names, no attribute access, no calls.
# Only numeric literals, +, -, *, /, //, %, **, parentheses, and unary +/-

_BIN_OPS: dict[type, Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type, Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError(f"unsupported expression node: {type(node).__name__}")


@register_tool("calculator")
def calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression safely.

    Supports numbers, +, -, *, /, //, %, **, parentheses and unary +/-
    on numeric literals. No variables, no function calls.
    """
    try:
        tree = ast.parse(expression, mode="eval")
        return str(_safe_eval(tree))
    except Exception as exc:
        return f"Error: {exc}"


@register_tool("echo")
def echo(text: str) -> str:
    """Echo the input text back verbatim. Useful for debugging the agent loop."""
    return text


# ---------------------------------------------------------------------------
# Default registry
# ---------------------------------------------------------------------------

def default_registry() -> ToolRegistry:
    """Return a fresh registry pre-populated with all built-in tools."""
    return ToolRegistry(_BUILTIN)
