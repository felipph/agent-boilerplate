"""YAML configuration with env var substitution.

The loader is the ONLY place in the codebase that reads environment variables.
All other modules receive a fully-resolved `AppConfig` instance and stay
agnostic of the environment.

Before substitution, `load_config()` calls `dotenv.load_dotenv()` to populate
`os.environ` from a `.env` file in the current working directory (if one
exists and `python-dotenv` is installed). Variables already in `os.environ`
are NOT overridden — shell exports always win.

Substitution syntax (inside string values):
    ${VAR}            -> os.environ["VAR"]; error if missing
    ${VAR:-default}   -> os.environ["VAR"]; fallback to `default`
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

# Drop this import and the load_dotenv() call below if forking without python-dotenv.
from dotenv import load_dotenv


# ---------------------------------------------------------------------------
# Schema — validated after env var expansion.
# ---------------------------------------------------------------------------

class ModelConfig(BaseModel):
    """LLM settings.

    `credentials` carries provider-specific secrets (api_key, etc.).
    `extra` carries free-form kwargs forwarded to the provider SDK
    (e.g. top_p, top_k). Keep both narrow.
    """

    model_config = ConfigDict(extra="forbid")

    provider: str = "gemini"
    name: str = "gemini-2.5-flash"
    temperature: float = 0.7
    max_output_tokens: int | None = None
    reasoning_level: str = "medium"  # low | medium | high
    credentials: dict[str, Any] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)


class ToolsConfig(BaseModel):
    """Tool selection.

    `enabled` lists tool names that must be present in the active registry.
    `config` is reserved for future per-tool runtime config.
    """

    model_config = ConfigDict(extra="forbid")

    enabled: list[str] = Field(default_factory=list)
    config: dict[str, dict[str, Any]] = Field(default_factory=dict)


class PromptConfig(BaseModel):
    """System prompt as a Jinja2 template + variable map."""

    model_config = ConfigDict(extra="forbid")

    template: str
    variables: dict[str, Any] = Field(default_factory=dict)


class AgentConfig(BaseModel):
    """Top-level agent config block."""

    model_config = ConfigDict(extra="forbid")

    name: str = "agent"
    model: ModelConfig = Field(default_factory=ModelConfig)
    tools: ToolsConfig = Field(default_factory=ToolsConfig)
    prompt: PromptConfig
    recursion_limit: int = 25


class AppConfig(BaseModel):
    """Root config object."""

    model_config = ConfigDict(extra="ignore")

    agent: AgentConfig
    ui: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Env var substitution.
# ---------------------------------------------------------------------------

_ENV_VAR_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def _expand_env_vars(node: Any) -> Any:
    """Recursively replace ${VAR} / ${VAR:-default} placeholders."""
    if isinstance(node, str):
        def replace(match: re.Match[str]) -> str:
            var, default = match.group(1), match.group(2)
            value = os.environ.get(var)
            if value is not None:
                return value
            if default is not None:
                return default
            raise ValueError(
                f"Environment variable '{var}' is not set and no default "
                f"was provided in the config"
            )
        return _ENV_VAR_PATTERN.sub(replace, node)
    if isinstance(node, dict):
        return {k: _expand_env_vars(v) for k, v in node.items()}
    if isinstance(node, list):
        return [_expand_env_vars(v) for v in node]
    return node


# ---------------------------------------------------------------------------
# Public loader.
# ---------------------------------------------------------------------------

def load_config(path: str | Path) -> AppConfig:
    """Read a YAML config, expand env vars, validate, return AppConfig.

    Raises FileNotFoundError / ValueError / pydantic.ValidationError on
    problems — no silent fallbacks.
    """
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    # Populate os.environ from .env (CWD). Shell exports take precedence.
    # Explicit dotenv_path avoids find_dotenv()'s frame-walking, which fails
    # under `python -c` and similar contexts. See ADR-0004.
    load_dotenv(dotenv_path=Path.cwd() / ".env")

    with open(config_path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)

    if raw is None:
        raise ValueError(f"Config file is empty: {config_path}")

    expanded = _expand_env_vars(raw)
    return AppConfig.model_validate(expanded)
