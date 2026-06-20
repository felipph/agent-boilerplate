"""CLI entry point: python -m agent --config config.yaml "your message"

Useful for quick smoke tests without spinning up Streamlit.
"""
from __future__ import annotations

import argparse

from .agent import Agent


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the agent from the CLI.")
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to the YAML config (default: config.yaml)",
    )
    parser.add_argument(
        "message",
        nargs="?",
        default="Hello, who are you?",
        help="User message to send to the agent.",
    )
    args = parser.parse_args()

    agent = Agent.from_config_file(args.config)
    result = agent.invoke(args.message)

    for m in result.get("messages", []):
        if getattr(m, "type", "") == "ai":
            content = m.content
            print(content if isinstance(content, str) else str(content))


if __name__ == "__main__":
    main()
