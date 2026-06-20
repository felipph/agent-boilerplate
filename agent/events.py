"""In-memory event log for the debug panel.

Records whatever the agent did during a session — config snapshots, system
prompt, streamed messages, tool calls, errors — with timestamps. Bounded by
`max_size` so long sessions don't grow without limit.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Deque


@dataclass(frozen=True)
class AgentEvent:
    timestamp: str
    kind: str
    data: Any


class EventLog:
    """Bounded ring buffer of agent activity."""

    def __init__(self, max_size: int = 500) -> None:
        self._events: Deque[AgentEvent] = deque(maxlen=max_size)

    def add(self, kind: str, data: Any) -> None:
        self._events.append(AgentEvent(
            timestamp=datetime.now().isoformat(timespec="seconds"),
            kind=kind,
            data=data,
        ))

    def all(self) -> list[AgentEvent]:
        return list(self._events)

    def clear(self) -> None:
        self._events.clear()

    def __len__(self) -> int:
        return len(self._events)
