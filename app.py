"""Streamlit playground for the agent.

Run with:
    streamlit run app.py

A app expõe um chat no painel principal e uma sidebar de debug com três
abas: Config, Prompt e Events. A aba Events mostra uma linha do tempo
de turnos construída incrementalmente durante o stream do agente
(`st.session_state["debug_turns"]`). O dump bruto dos eventos do
LangGraph continua disponível em `agent.events` e é mostrado num
expander colapsável dentro da mesma aba para diagnóstico avançado.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import streamlit as st

from agent import Agent


def render_debug_turns(turns: list[dict]) -> None:
    """Renderiza a linha do tempo de turnos da sessão na aba Events."""
    if not turns:
        st.caption(
            f"_{len(turns)} turnos registrados · {len(agent.events)} eventos "
            f"brutos_"
        )
        st.caption("_Nenhum turno registrado ainda. Envie uma mensagem._")
        return

    st.caption(
        f"{len(turns)} turnos registrados · {len(agent.events)} eventos brutos"
    )
    total = len(turns)
    for idx, turn in enumerate(reversed(turns)):
        turn_no = total - idx
        role = turn.get("role", "")
        ts = turn.get("ts", "")

        if role == "user":
            header = f"👤 Usuário · turno {turn_no} · {ts}"
        elif role == "assistant":
            header = f"🤖 Assistente · turno {turn_no} · {ts}"
        elif role == "tool":
            header = f"🔧 Tool: {turn.get('name', '?')} · turno {turn_no} · {ts}"
        else:
            header = f"❓ {role} · turno {turn_no} · {ts}"

        with st.container(border=True):
            st.markdown(header)

            if role == "tool":
                st.markdown("**Args**")
                st.code(str(turn.get("args", "")), language="json")
                st.markdown("**Result**")
                st.code(str(turn.get("result", "")), language="text")
            else:
                content = turn.get("content", "")
                if content:
                    st.markdown(content)
                for tc in turn.get("tool_calls", []):
                    with st.expander(f"🔧 {tc.get('name', '?')}", expanded=False):
                        st.code(str(tc.get("args", "")), language="json")

    with st.expander("▸ Eventos brutos (avançado)", expanded=False):
        events = list(reversed(agent.events.all()))
        for evt in events[:50]:
            with st.expander(f"[{evt.timestamp}] {evt.kind}"):
                st.json(to_jsonable(evt.data))



# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Agent Playground",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# Event serialization (for st.json)
# ---------------------------------------------------------------------------

def to_jsonable(obj):
    """Best-effort conversion to a structure streamlit can render."""
    try:
        from langchain_core.messages import BaseMessage
        if isinstance(obj, BaseMessage):
            content = obj.content
            content_str = content if isinstance(content, str) else str(content)
            return {
                "type": obj.type,
                "content": content_str,
                "name": getattr(obj, "name", None),
                "tool_calls": getattr(obj, "tool_calls", None),
                "tool_call_id": getattr(obj, "tool_call_id", None),
            }
    except Exception:
        pass
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    return repr(obj)


# ---------------------------------------------------------------------------
# Sidebar — Configuration
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("⚙️ Configuration")

    config_path = st.text_input("Config file", value="config.yaml")

    cols = st.columns(2)
    if cols[0].button("🔄 Reload", use_container_width=True):
        for key in ("agent", "messages", "debug_turns", "config_path"):
            st.session_state.pop(key, None)
        st.rerun()
    if cols[1].button("🧹 Clear chat", use_container_width=True):
        st.session_state["messages"] = []
        st.session_state["debug_turns"] = []
        if "agent" in st.session_state:
            st.session_state.agent.events.clear()
        st.rerun()


# ---------------------------------------------------------------------------
# Load agent (cached by config path)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def _make_agent(path: str) -> Agent:
    return Agent.from_config_file(path)


try:
    if st.session_state.get("config_path") != config_path:
        for key in ("agent", "messages", "debug_turns"):
            st.session_state.pop(key, None)
        st.session_state["config_path"] = config_path

    agent = _make_agent(config_path)
except FileNotFoundError:
    st.error(
        f"Config file not found: `{config_path}`. "
        f"Copy `config.example.yaml` to `config.yaml` and try again."
    )
    st.stop()
except Exception as exc:
    st.exception(exc)
    st.stop()

st.session_state.setdefault("messages", [])
st.session_state.setdefault("debug_turns", [])


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

cfg = agent.config.agent
ui_cfg = agent.config.ui

title = ui_cfg.get("title", agent.config.agent.name)
icon = ui_cfg.get("page_icon", "🤖")

st.title(f"{icon} {title}")
st.caption(
    f"Provider: `{cfg.model.provider}` · "
    f"Model: `{cfg.model.name}` · "
    f"Reasoning: `{cfg.model.reasoning_level}` · "
    f"Tools: {', '.join(f'`{t}`' for t in agent.tool_names) or '_none_'}"
)


# ---------------------------------------------------------------------------
# Render chat history
# ---------------------------------------------------------------------------

def render_tool_call(tc: dict) -> None:
    with st.status(f"🔧 {tc['name']}", state="complete", expanded=False):
        st.markdown("**Input**")
        st.code(str(tc.get("args", "")), language="json")
        st.markdown("**Output**")
        st.code(str(tc.get("result", "")), language="text")


for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        for tc in msg.get("tool_calls", []):
            render_tool_call(tc)


# ---------------------------------------------------------------------------
# Chat input
# ---------------------------------------------------------------------------

def _ts() -> str:
    """ISO 8601 com precisão de segundos — mesmo formato de `EventLog`."""
    return datetime.now().isoformat(timespec="seconds")


def _content_to_text(content: Any) -> str:
    """Normaliza `content` (str | list[dict|str]) em texto plano."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            p.get("text", "") if isinstance(p, dict) else str(p)
            for p in content
        )
    return str(content)


if prompt := st.chat_input("Send a message..."):
    st.session_state["messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        response_placeholder = st.empty()

        turns: list[dict] = [{"role": "user", "content": prompt, "ts": _ts()}]
        # wrapper mutável de uma string — contorna a ausência de enclosing
        # function scope (with/if não criam um) para reatribuir do flush
        current_text: list[str] = [""]
        current_calls: dict[str, dict] = {}

        full_response: str = ""
        chat_tool_calls: list[dict] = []

        def flush_assistant(tool_calls: list[dict] | None = None) -> None:
            text = current_text[0]
            calls = tool_calls if tool_calls is not None else list(current_calls.values())
            if not text and not calls:
                return
            turns.append({
                "role": "assistant",
                "content": text,
                "tool_calls": [
                    {"name": c["name"], "args": c.get("args", "")}
                    for c in calls
                ],
                "ts": _ts(),
            })
            current_text[0] = ""

        try:
            for mode, event in agent.stream(prompt):
                if mode == "messages":
                    msg_chunk = event[0] if isinstance(event, tuple) else event
                    chunk_type = getattr(msg_chunk, "type", "")
                    chunk_content = getattr(msg_chunk, "content", "") or ""

                    if chunk_type == "tool":
                        # tool result pode chegar via "messages" antes/depois
                        # do "updates" correspondente
                        tc_id = getattr(msg_chunk, "tool_call_id", None)
                        if tc_id and tc_id in current_calls:
                            current_calls[tc_id]["result"] = _content_to_text(
                                chunk_content
                            )
                    else:
                        text = _content_to_text(chunk_content)
                        current_text[0] += text
                        full_response += text
                        if text:
                            response_placeholder.markdown(full_response + "▌")

                elif mode == "updates":
                    for _node, node_state in event.items():
                        msgs = (
                            node_state.get("messages", [])
                            if isinstance(node_state, dict)
                            else []
                        )
                        for m in msgs:
                            if getattr(m, "tool_calls", None):
                                flush_assistant(tool_calls=list(m.tool_calls))
                                for tc in m.tool_calls:
                                    current_calls[tc["id"]] = {
                                        "name": tc["name"],
                                        "args": tc["args"],
                                        "result": "",
                                    }
                            if (
                                getattr(m, "type", "") == "tool"
                                and getattr(m, "tool_call_id", None)
                                and getattr(m, "tool_call_id") in current_calls
                            ):
                                tc_id = m.tool_call_id
                                current_calls[tc_id]["result"] = _content_to_text(
                                    m.content
                                )
                                info = current_calls.pop(tc_id)
                                turns.append({
                                    "role": "tool",
                                    "name": info["name"],
                                    "args": info["args"],
                                    "result": info["result"],
                                    "ts": _ts(),
                                })
                                chat_tool_calls.append(info)
        except Exception as exc:
            response_placeholder.error(f"Error during agent run: {exc}")
            st.session_state["messages"].append({
                "role": "assistant",
                "content": f"_Error: {exc}_",
                "tool_calls": [],
            })
            flush_assistant()
        else:
            response_placeholder.markdown(full_response or "_(no response)_")
            flush_assistant()
            for tc in chat_tool_calls:
                render_tool_call(tc)
            st.session_state["messages"].append({
                "role": "assistant",
                "content": full_response,
                "tool_calls": chat_tool_calls,
            })

        st.session_state["debug_turns"].extend(turns)


# ---------------------------------------------------------------------------
# Debug Panel
# ---------------------------------------------------------------------------

with st.sidebar:
    st.divider()
    st.header("🐛 Debug Panel")

    tab_cfg, tab_prompt, tab_events = st.tabs(["Config", "Prompt", "Events"])

    with tab_cfg:
        st.caption("Resolved YAML (env vars already expanded).")
        st.json(to_jsonable(agent.config.model_dump()))

    with tab_prompt:
        st.caption("Rendered system prompt.")
        st.code(agent.system_prompt, language="markdown")

    with tab_events:
        render_debug_turns(st.session_state["debug_turns"])

