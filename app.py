"""Streamlit playground for the agent.

Run with:
    streamlit run app.py

The app exposes a chat UI on the main panel and a debug sidebar with three
tabs: Config, Prompt, and Events. The debug panel reads from
`agent.events` and the live message history.
"""
from __future__ import annotations

import streamlit as st

from agent import Agent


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
        for key in ("agent", "messages", "debug_log", "config_path"):
            st.session_state.pop(key, None)
        st.rerun()
    if cols[1].button("🧹 Clear chat", use_container_width=True):
        st.session_state["messages"] = []
        st.session_state["debug_log"] = []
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
        for key in ("agent", "messages", "debug_log"):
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
st.session_state.setdefault("debug_log", [])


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

if prompt := st.chat_input("Send a message..."):
    st.session_state["messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        response_placeholder = st.empty()
        full_response = ""
        partial_calls: dict[str, dict] = {}

        try:
            for mode, event in agent.stream(prompt):
                st.session_state["debug_log"].append(
                    {"mode": mode, "event": to_jsonable(event)}
                )

                if mode == "messages":
                    # event is (message_chunk, metadata)
                    msg_chunk = event[0] if isinstance(event, tuple) else event
                    chunk_text = getattr(msg_chunk, "content", "") or ""
                    if isinstance(chunk_text, list):
                        chunk_text = "".join(
                            p.get("text", "") if isinstance(p, dict) else str(p)
                            for p in chunk_text
                        )
                    if chunk_text:
                        full_response += chunk_text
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
                                for tc in m.tool_calls:
                                    partial_calls[tc["id"]] = {
                                        "name": tc["name"],
                                        "args": tc["args"],
                                        "result": "",
                                    }
                            if (
                                getattr(m, "type", "") == "tool"
                                and getattr(m, "tool_call_id", None)
                                and getattr(m, "tool_call_id") in partial_calls
                            ):
                                partial_calls[m.tool_call_id]["result"] = m.content
        except Exception as exc:
            response_placeholder.error(f"Error during agent run: {exc}")
            st.session_state["messages"].append({
                "role": "assistant",
                "content": f"_Error: {exc}_",
                "tool_calls": [],
            })
        else:
            response_placeholder.markdown(full_response or "_(no response)_")
            tool_calls = list(partial_calls.values())
            for tc in tool_calls:
                render_tool_call(tc)
            st.session_state["messages"].append({
                "role": "assistant",
                "content": full_response,
                "tool_calls": tool_calls,
            })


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
        st.caption(f"{len(agent.events)} events recorded this session")
        events = list(reversed(agent.events.all()))
        for evt in events[:50]:
            with st.expander(f"[{evt.timestamp}] {evt.kind}"):
                st.json(to_jsonable(evt.data))
