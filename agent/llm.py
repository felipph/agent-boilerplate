"""LLM provider abstraction.

`LLMProvider` is the contract; each provider subclass knows how to build a
LangChain chat model from a `ModelConfig`. The factory `get_provider` looks
them up by name.

To add a new provider (OpenAI, Anthropic, Bedrock, ...):
    1. Subclass `LLMProvider` and implement `create`.
    2. Register it in `_PROVIDERS`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from langchain_core.language_models import BaseChatModel

from .config import ModelConfig


class LLMProvider(ABC):
    """Abstract LLM provider."""

    name: str = ""

    @abstractmethod
    def create(self, config: ModelConfig) -> BaseChatModel:
        """Build a chat model from a validated `ModelConfig`."""
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Gemini
# ---------------------------------------------------------------------------

class GeminiProvider(LLMProvider):
    """Google Gemini via `langchain-google-genai`.

    Requires `credentials.api_key` in the model config:

        model:
          provider: gemini
          credentials:
            api_key: ${GEMINI_API_KEY}
    """

    name = "gemini"

    # reasoning_level -> thinking_budget tokens.
    # 0 disables thinking; non-zero enables it (Gemini 2.5+).
    # See: https://ai.google.dev/gemini-api/docs/thinking
    _REASONING_BUDGET: dict[str, int] = {
        "low": 0,
        "medium": 1024,
        "high": 8192,
    }

    def create(self, config: ModelConfig) -> BaseChatModel:
        # Local import keeps the dependency optional and speeds startup when
        # another provider is used.
        from langchain_google_genai import ChatGoogleGenerativeAI

        api_key = config.credentials.get("api_key")
        if not api_key:
            raise ValueError(
                "Gemini provider requires 'credentials.api_key' in the model "
                "config. Use ${GEMINI_API_KEY} in your YAML to pull from the "
                "environment."
            )

        kwargs: dict[str, Any] = {
            "model": config.name,
            "temperature": config.temperature,
            "google_api_key": api_key,
        }

        if config.max_output_tokens is not None:
            kwargs["max_output_tokens"] = config.max_output_tokens

        budget = self._REASONING_BUDGET.get(config.reasoning_level)
        if budget is not None:
            kwargs["thinking_budget"] = budget

        # Forward any provider-specific extras (top_p, top_k, safety_settings, ...)
        kwargs.update(config.extra)

        return ChatGoogleGenerativeAI(**kwargs)


# ---------------------------------------------------------------------------
# OpenRouter
# ---------------------------------------------------------------------------

class OpenRouterProvider(LLMProvider):
    """OpenRouter (https://openrouter.ai) — unified API for 300+ models.

    OpenRouter exposes an OpenAI-compatible chat completions endpoint, so we
    use `langchain-openai`'s `ChatOpenAI` pointed at OpenRouter's `base_url`.

    Requires `credentials.api_key` in the model config. Get a key at
    https://openrouter.ai/keys.

    Example::

        model:
          provider: openrouter
          name: openai/gpt-4o-mini        # provider/model-slug
          credentials:
            api_key: ${OPENROUTER_API_KEY}
    """

    name = "openrouter"

    _BASE_URL = "https://openrouter.ai/api/v1"

    # reasoning_level -> OpenRouter `reasoning.effort` (normalized upstream).
    # https://openrouter.ai/docs/features/reasoning
    _REASONING_EFFORT: dict[str, str] = {
        "low": "low",
        "medium": "medium",
        "high": "high",
    }

    def create(self, config: ModelConfig) -> BaseChatModel:
        # Local import keeps the dependency optional and speeds startup when
        # another provider is used.
        from langchain_openai import ChatOpenAI

        api_key = config.credentials.get("api_key")
        if not api_key:
            raise ValueError(
                "OpenRouter provider requires 'credentials.api_key' in the "
                "model config. Use ${OPENROUTER_API_KEY} in your YAML to pull "
                "from the environment. Get a key at https://openrouter.ai/keys"
            )

        # Optional site identification — OpenRouter uses these for rankings.
        # Override or extend via `extra.default_headers`.
        default_headers: dict[str, str] = {
            "HTTP-Referer": "https://github.com/agent-boilerplate",
            "X-Title": "Agent Boilerplate",
        }

        kwargs: dict[str, Any] = {
            "model": config.name,
            "temperature": config.temperature,
            "api_key": api_key,
            "base_url": self._BASE_URL,
            "default_headers": default_headers,
        }

        if config.max_output_tokens is not None:
            kwargs["max_tokens"] = config.max_output_tokens

        # reasoning_level -> OpenRouter's normalized `reasoning` field.
        # langchain-openai 1.x exposes a dedicated `reasoning` parameter
        # (not via model_kwargs), so we set it as a top-level kwarg.
        reasoning: dict[str, Any] = {}
        effort = self._REASONING_EFFORT.get(config.reasoning_level)
        if effort is not None:
            reasoning["effort"] = effort

        # Pop nested keys we handle specially so they don't collide with
        # the reasoning mapping or the default_headers reference.
        extras = dict(config.extra)
        if "reasoning" in extras:
            reasoning.update(extras.pop("reasoning"))
        if reasoning:
            kwargs["reasoning"] = reasoning

        if "default_headers" in extras:
            default_headers.update(extras.pop("default_headers"))

        # Pass remaining extras as top-level kwargs (top_p, frequency_penalty,
        # presence_penalty, seed, logit_bias, etc. all have dedicated fields
        # on ChatOpenAI). `model_kwargs` is the escape hatch for anything
        # not exposed as a top-level field.
        if "model_kwargs" in extras:
            kwargs["model_kwargs"] = extras.pop("model_kwargs")

        kwargs.update(extras)

        return ChatOpenAI(**kwargs)


# ---------------------------------------------------------------------------
# Registry / factory
# ---------------------------------------------------------------------------

_PROVIDERS: dict[str, type[LLMProvider]] = {
    "gemini": GeminiProvider,
    "openrouter": OpenRouterProvider,
}


def get_provider(name: str) -> LLMProvider:
    """Return a provider instance by name.

    Raises ValueError for unknown providers.
    """
    cls = _PROVIDERS.get(name)
    if cls is None:
        raise ValueError(
            f"Unknown LLM provider '{name}'. "
            f"Registered: {sorted(_PROVIDERS)}. "
            f"Add one in agent.llm."
        )
    return cls()


def register_provider(cls: type[LLMProvider]) -> type[LLMProvider]:
    """Class decorator to register a custom provider."""
    if not cls.name:
        raise ValueError(f"{cls.__name__} must define a non-empty `name`")
    if cls.name in _PROVIDERS:
        raise ValueError(f"Provider '{cls.name}' already registered")
    _PROVIDERS[cls.name] = cls
    return cls
