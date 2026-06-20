"""Agent orchestrator.

Composes an LLM (from a provider), a set of tools (from a registry), and a
rendered system prompt (from the config) into a LangGraph ReAct agent.

Public surface:
    Agent(config, registry=None)
    Agent.from_config_file(path)
    agent.stream(message)   -> Iterator[(mode, event)]
    agent.invoke(message)   -> final state dict
    agent.events            -> EventLog  (read by the debug panel)
"""
from __future__ import annotations

from typing import Any, Iterator

from langgraph.prebuilt import create_react_agent

from .config import AppConfig, load_config
from .events import EventLog
from .llm import get_provider
from .prompts import render_prompt
from .tools import ToolRegistry, default_registry


class Agent:
    """AI Agent.

    Wiring is straightforward:
        config -> LLM (via provider)
                -> tools (via registry)
                -> system prompt (Jinja2 render)
                -> LangGraph ReAct agent.

    The agent records every interaction in `self.events` for the UI's debug
    panel. Stream consumers can iterate over both message chunks and graph
    updates simultaneously.
    """

    def __init__(
        self,
        config: AppConfig,
        registry: ToolRegistry | None = None,
    ) -> None:
        self.config = config
        self.events = EventLog()

        # 1. LLM --------------------------------------------------------------
        provider = get_provider(config.agent.model.provider)
        self.llm = provider.create(config.agent.model)
        self.events.add("config", {
            "provider": config.agent.model.provider,
            "model": config.agent.model.name,
            "temperature": config.agent.model.temperature,
            "reasoning_level": config.agent.model.reasoning_level,
        })

        # 2. Tools ------------------------------------------------------------
        registry = registry or default_registry()
        self.tool_names: list[str] = list(config.agent.tools.enabled)
        self.tools: list[Any] = registry.get_many(self.tool_names)
        self.events.add("tools", {"enabled": self.tool_names})

        # 3. System prompt ----------------------------------------------------
        self.system_prompt: str = render_prompt(
            config.agent.prompt.template,
            config.agent.prompt.variables,
        )
        self.events.add("system_prompt", self.system_prompt)

        # 4. LangGraph agent --------------------------------------------------
        self._graph = create_react_agent(
            model=self.llm,
            tools=self.tools,
            prompt=self.system_prompt,
        )

    # ----- Streaming API ---------------------------------------------------

    def stream(self, message: str) -> Iterator[tuple[str, Any]]:
        """Run one user turn and yield `(mode, event)` tuples.

        Modes:
            "messages" — token-level chunks of AI text (and tool messages).
            "updates"  — per-node state deltas (AI tool-calls, tool results).
        """
        try:
            for mode, event in self._graph.stream(
                {"messages": [("user", message)]},
                stream_mode=["messages", "updates"],
                config={"recursion_limit": self.config.agent.recursion_limit},
            ):
                self.events.add(mode, _to_jsonable(event))
                yield mode, event
        except Exception as exc:
            self.events.add("error", {"type": type(exc).__name__, "message": str(exc)})
            raise

    def invoke(self, message: str) -> dict[str, Any]:
        """Single-shot invocation. Returns the final graph state."""
        try:
            result = self._graph.invoke(
                {"messages": [("user", message)]},
                config={"recursion_limit": self.config.agent.recursion_limit},
            )
            self.events.add("invoke", _to_jsonable(result))
            return result
        except Exception as exc:
            self.events.add("error", {"type": type(exc).__name__, "message": str(exc)})
            raise

    # ----- Factory --------------------------------------------------------

    @classmethod
    def from_config_file(cls, path: str) -> "Agent":
        """Build an Agent directly from a YAML config file path."""
        return cls(load_config(path))


# ---------------------------------------------------------------------------
# Serialization helper for the event log + Streamlit panel.
# ---------------------------------------------------------------------------

def _to_jsonable(obj: Any) -> Any:
    """Best-effort conversion of LangChain objects into JSON-friendly shapes."""
    try:
        from langchain_core.messages import BaseMessage
        if isinstance(obj, BaseMessage):
            return {
                "type": obj.type,
                "content": (
                    obj.content if isinstance(obj.content, str)
                    else _to_jsonable(obj.content)
                ),
                "name": getattr(obj, "name", None),
                "tool_calls": getattr(obj, "tool_calls", None),
                "tool_call_id": getattr(obj, "tool_call_id", None),
            }
    except Exception:
        pass

    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(v) for v in obj]
    if isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    return repr(obj)
